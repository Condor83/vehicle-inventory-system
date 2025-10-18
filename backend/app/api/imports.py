"""Import API endpoints for spreadsheet processing."""
import os
import json
from typing import List, Dict, Any, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.orm import Session
from sqlalchemy import and_
import pandas as pd
from io import BytesIO

from app.core.database import get_db
from app.models import Dealer, Vehicle, DealerInventory, InventoryStatus
from app.schemas.inventory import InventoryResponse

router = APIRouter()


def normalize_vin(vin: str) -> str:
    """Normalize VIN to uppercase and remove spaces."""
    if not vin:
        return None
    return str(vin).strip().upper().replace(" ", "")


def parse_price(price_str: Any) -> float:
    """Parse price from various formats."""
    if pd.isna(price_str) or price_str is None:
        return None

    # Convert to string and clean
    price_str = str(price_str)
    # Remove currency symbols and commas
    price_str = price_str.replace("$", "").replace(",", "").replace(" ", "")

    try:
        return float(price_str)
    except (ValueError, TypeError):
        return None


@router.post("/spreadsheet")
async def import_spreadsheet(
    file: UploadFile = File(...),
    dealer_id: int = Form(...),
    update_existing: bool = Form(True),
    db: Session = Depends(get_db)
):
    """Import inventory data from Excel or CSV spreadsheet."""

    # Verify dealer exists
    dealer = db.query(Dealer).filter(Dealer.id == dealer_id).first()
    if not dealer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dealer with ID {dealer_id} not found"
        )

    # Validate file type
    file_extension = os.path.splitext(file.filename)[1].lower()
    if file_extension not in [".xlsx", ".xls", ".csv"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Please upload an Excel (.xlsx, .xls) or CSV file"
        )

    try:
        # Read file into pandas DataFrame
        file_content = await file.read()

        if file_extension == ".csv":
            df = pd.read_csv(BytesIO(file_content))
        else:
            df = pd.read_excel(BytesIO(file_content))

        # Standardize column names (handle common variations)
        column_mapping = {
            'vin': ['vin', 'vin_number', 'vehicle_id', 'vin#'],
            'make': ['make', 'manufacturer', 'brand'],
            'model': ['model', 'model_name'],
            'year': ['year', 'model_year', 'yr'],
            'trim': ['trim', 'trim_level', 'package'],
            'stock_number': ['stock', 'stock_number', 'stock_no', 'stock#'],
            'advertised_price': ['price', 'advertised_price', 'sale_price', 'asking_price', 'internet_price'],
            'msrp': ['msrp', 'sticker_price', 'list_price'],
            'invoice_price': ['invoice', 'invoice_price', 'dealer_cost'],
            'status': ['status', 'availability', 'available'],
            'mileage': ['mileage', 'miles', 'odometer'],
            'exterior_color': ['exterior_color', 'ext_color', 'color'],
            'interior_color': ['interior_color', 'int_color'],
            'body_style': ['body_style', 'body_type', 'type'],
            'engine': ['engine', 'engine_type'],
            'transmission': ['transmission', 'trans'],
            'drivetrain': ['drivetrain', 'drive_type', 'drive'],
            'fuel_type': ['fuel_type', 'fuel'],
            'special_offers': ['special_offers', 'offers', 'incentives'],
            'dealer_discount': ['dealer_discount', 'discount'],
        }

        # Rename columns based on mapping
        df_columns_lower = [col.lower().strip() for col in df.columns]
        renamed_columns = {}

        for standard_name, variations in column_mapping.items():
            for col_idx, col in enumerate(df_columns_lower):
                if col in variations:
                    renamed_columns[df.columns[col_idx]] = standard_name
                    break

        df.rename(columns=renamed_columns, inplace=True)

        # Validate required columns
        required_columns = ['vin']
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Missing required columns: {', '.join(missing_columns)}"
            )

        # Process data
        stats = {
            "total_rows": len(df),
            "vehicles_created": 0,
            "vehicles_updated": 0,
            "inventory_created": 0,
            "inventory_updated": 0,
            "errors": []
        }

        for idx, row in df.iterrows():
            try:
                # Skip rows without VIN
                if pd.isna(row.get('vin')):
                    continue

                vin = normalize_vin(row['vin'])
                if not vin or len(vin) != 17:
                    stats["errors"].append(f"Row {idx + 2}: Invalid VIN '{row.get('vin')}'")
                    continue

                # Check if vehicle exists
                vehicle = db.query(Vehicle).filter(Vehicle.vin == vin).first()

                if not vehicle:
                    # Create new vehicle
                    vehicle_data = {
                        "vin": vin,
                        "make": row.get('make', 'Unknown'),
                        "model": row.get('model', 'Unknown'),
                        "year": int(row.get('year', datetime.now().year)) if not pd.isna(row.get('year')) else datetime.now().year,
                    }

                    # Add optional vehicle fields
                    optional_vehicle_fields = [
                        'trim', 'body_style', 'engine', 'transmission', 'drivetrain',
                        'fuel_type', 'exterior_color', 'interior_color', 'mileage',
                        'mpg_city', 'mpg_highway', 'features'
                    ]

                    for field in optional_vehicle_fields:
                        if field in row and not pd.isna(row[field]):
                            if field == 'mileage':
                                vehicle_data[field] = int(row[field])
                            elif field in ['mpg_city', 'mpg_highway']:
                                vehicle_data[field] = int(row[field])
                            else:
                                vehicle_data[field] = str(row[field])

                    # Add pricing fields
                    if 'msrp' in row:
                        vehicle_data['msrp'] = parse_price(row['msrp'])
                    if 'invoice_price' in row:
                        vehicle_data['invoice_price'] = parse_price(row['invoice_price'])

                    vehicle = Vehicle(**vehicle_data)
                    db.add(vehicle)
                    stats["vehicles_created"] += 1

                elif update_existing:
                    # Update existing vehicle if fields provided
                    updated = False
                    update_fields = ['make', 'model', 'year', 'trim', 'msrp', 'invoice_price']

                    for field in update_fields:
                        if field in row and not pd.isna(row[field]):
                            current_value = getattr(vehicle, field)
                            new_value = row[field]

                            if field in ['msrp', 'invoice_price']:
                                new_value = parse_price(new_value)
                            elif field == 'year':
                                new_value = int(new_value)

                            if current_value != new_value:
                                setattr(vehicle, field, new_value)
                                updated = True

                    if updated:
                        stats["vehicles_updated"] += 1

                # Check if inventory exists
                inventory = db.query(DealerInventory).filter(
                    and_(
                        DealerInventory.dealer_id == dealer_id,
                        DealerInventory.vin == vin
                    )
                ).first()

                if not inventory:
                    # Create new inventory item
                    inventory_data = {
                        "dealer_id": dealer_id,
                        "vin": vin,
                        "status": InventoryStatus.AVAILABLE,
                        "first_seen_date": datetime.utcnow(),
                        "last_seen_date": datetime.utcnow()
                    }

                    # Add optional inventory fields
                    if 'stock_number' in row and not pd.isna(row['stock_number']):
                        inventory_data['stock_number'] = str(row['stock_number'])

                    if 'advertised_price' in row:
                        price = parse_price(row['advertised_price'])
                        if price:
                            inventory_data['advertised_price'] = price

                    if 'dealer_discount' in row:
                        discount = parse_price(row['dealer_discount'])
                        if discount:
                            inventory_data['dealer_discount'] = discount

                    if 'status' in row and not pd.isna(row['status']):
                        status_str = str(row['status']).lower()
                        if 'sold' in status_str:
                            inventory_data['status'] = InventoryStatus.SOLD
                        elif 'pending' in status_str:
                            inventory_data['status'] = InventoryStatus.PENDING
                        elif 'transit' in status_str:
                            inventory_data['status'] = InventoryStatus.IN_TRANSIT

                    if 'special_offers' in row and not pd.isna(row['special_offers']):
                        inventory_data['special_offers'] = str(row['special_offers'])

                    inventory = DealerInventory(**inventory_data)

                    # Calculate price deltas
                    inventory.vehicle = vehicle  # Set relationship for calculation
                    inventory.calculate_price_deltas()

                    db.add(inventory)
                    stats["inventory_created"] += 1

                elif update_existing:
                    # Update existing inventory
                    updated = False

                    if 'advertised_price' in row:
                        new_price = parse_price(row['advertised_price'])
                        if new_price and new_price != inventory.advertised_price:
                            inventory.advertised_price = new_price
                            inventory.last_price_update = datetime.utcnow()
                            updated = True

                    if 'stock_number' in row and not pd.isna(row['stock_number']):
                        inventory.stock_number = str(row['stock_number'])
                        updated = True

                    if 'status' in row and not pd.isna(row['status']):
                        status_str = str(row['status']).lower()
                        if 'sold' in status_str:
                            inventory.status = InventoryStatus.SOLD
                        elif 'available' in status_str:
                            inventory.status = InventoryStatus.AVAILABLE
                        updated = True

                    # Update last seen date
                    inventory.last_seen_date = datetime.utcnow()

                    # Recalculate price deltas
                    if updated:
                        inventory.vehicle = vehicle
                        inventory.calculate_price_deltas()
                        stats["inventory_updated"] += 1

            except Exception as e:
                stats["errors"].append(f"Row {idx + 2}: {str(e)}")
                continue

        # Commit all changes
        db.commit()

        return {
            "status": "success",
            "dealer": dealer.name,
            "filename": file.filename,
            "stats": stats
        }

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing spreadsheet: {str(e)}"
        )


@router.post("/bulk-update")
async def bulk_update_inventory(
    updates: List[Dict[str, Any]],
    db: Session = Depends(get_db)
):
    """Bulk update inventory items."""
    stats = {
        "total": len(updates),
        "updated": 0,
        "errors": []
    }

    for update in updates:
        try:
            if 'id' not in update:
                stats["errors"].append("Missing inventory ID")
                continue

            inventory = db.query(DealerInventory).filter(
                DealerInventory.id == update['id']
            ).first()

            if not inventory:
                stats["errors"].append(f"Inventory ID {update['id']} not found")
                continue

            # Update fields
            for field, value in update.items():
                if field != 'id' and hasattr(inventory, field):
                    setattr(inventory, field, value)

            # Update last seen date
            inventory.last_seen_date = datetime.utcnow()

            # Recalculate price deltas if price changed
            if 'advertised_price' in update:
                inventory.calculate_price_deltas()
                inventory.last_price_update = datetime.utcnow()

            stats["updated"] += 1

        except Exception as e:
            stats["errors"].append(f"Error updating ID {update.get('id')}: {str(e)}")

    db.commit()

    return {
        "status": "success" if stats["updated"] > 0 else "partial",
        "stats": stats
    }