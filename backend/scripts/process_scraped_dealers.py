#!/usr/bin/env python3
"""
Process scraped dealer markdown and upsert Land Cruisers to database.
This script is called after Firecrawl MCP scraping completes.
"""

import sys
import re
import json
from pathlib import Path
from datetime import datetime
from decimal import Decimal
from typing import Dict, List

sys.path.append(str(Path(__file__).parent.parent))

from app.core.database import SessionLocal
from app.models.dealer import Dealer
from app.models.vehicle import Vehicle
from app.models.inventory import DealerInventory, InventoryStatus


def extract_pricing(context: str) -> Dict:
    """Extract pricing from vehicle context."""
    pricing = {}

    price_patterns = [
        (r'Total SRP[:\s]*\$?([\d,]+)', 'total_srp'),
        (r'TSRP[:\s]*\$?([\d,]+)', 'tsrp'),
        (r'MSRP[:\s]*\$?([\d,]+)', 'msrp'),
        (r'Internet Price[:\s]*\$?([\d,]+)', 'internet_price'),
        (r'Sale Price[:\s]*\$?([\d,]+)', 'sale_price'),
        (r'Advertised Price[:\s]*\$?([\d,]+)', 'advertised_price'),
        (r'Smart Price[:\s]*\$?([\d,]+)', 'smart_price'),
        (r'Vehicle Selling Price[:\s]*\$?([\d,]+)', 'selling_price'),
    ]

    for pattern, price_type in price_patterns:
        match = re.search(pattern, context, re.IGNORECASE)
        if match:
            try:
                price = int(match.group(1).replace(',', ''))
                if 50000 <= price <= 100000:  # Land Cruiser range
                    pricing[price_type] = price
                    if 'total_price' not in pricing:
                        pricing['total_price'] = price
            except ValueError:
                continue

    # Dealer discount
    discount_match = re.search(r'Dealer (?:Savings|Discount|Adjustment)[:\s]*-?\$?([\d,]+)', context, re.IGNORECASE)
    if discount_match:
        try:
            pricing['dealer_discount'] = int(discount_match.group(1).replace(',', ''))
        except ValueError:
            pass

    return pricing


def parse_land_cruiser_inventory(markdown: str, dealer_id: int, dealer_code: str) -> List[Dict]:
    """Parse Land Cruiser vehicles from markdown."""
    vehicles = []

    # Toyota VIN prefixes
    TOYOTA_VIN_PREFIXES = ['JTE', 'JTD', '4T1', '5YF', '7MU']

    # Find all potential VINs
    vin_pattern = r'\b([A-HJ-NPR-Z0-9]{17})\b'
    potential_vins = re.findall(vin_pattern, markdown)

    # Filter for Toyota VINs
    toyota_vins = [vin for vin in potential_vins
                  if any(vin.startswith(prefix) for prefix in TOYOTA_VIN_PREFIXES)]

    for vin in toyota_vins:
        # Get context around VIN
        vin_position = markdown.find(vin)
        if vin_position == -1:
            continue

        start = max(0, vin_position - 800)
        end = min(len(markdown), vin_position + 800)
        context = markdown[start:end]

        # Verify it's a Land Cruiser
        if not re.search(r'Land\s*Cruiser', context, re.IGNORECASE):
            continue

        vehicle = {
            'vin': vin,
            'dealer_id': dealer_id,
            'dealer_code': dealer_code
        }

        # Extract year
        year_match = re.search(r'(202[4-6])', context)
        if year_match:
            vehicle['year'] = int(year_match.group(1))

        # Extract pricing
        vehicle.update(extract_pricing(context))

        # Extract trim
        trim_match = re.search(r'Land\s*Cruiser\s+([A-Z0-9]+|1958|Base)', context, re.IGNORECASE)
        if trim_match:
            vehicle['trim'] = trim_match.group(1)

        # Extract colors
        ext_color_match = re.search(r'(?:Ext(?:erior)?|Color)[:\s]*([A-Za-z\s]+)', context)
        if ext_color_match:
            vehicle['exterior_color'] = ext_color_match.group(1).strip()

        int_color_match = re.search(r'(?:Int(?:erior)?)[:\s]*([A-Za-z\s]+)', context)
        if int_color_match:
            vehicle['interior_color'] = int_color_match.group(1).strip()

        # Extract stock
        stock_match = re.search(r'Stock\s*#?[:\s]*([A-Z0-9]+)', context, re.IGNORECASE)
        if stock_match:
            vehicle['stock'] = stock_match.group(1)

        # Extract status
        status_match = re.search(r'(In Stock|In Transit|In Production|On Order|Available)', context, re.IGNORECASE)
        if status_match:
            vehicle['status'] = status_match.group(1)

        # Only add if we have VIN and price
        if 'vin' in vehicle and any(key in vehicle for key in ['total_price', 'msrp', 'tsrp', 'total_srp']):
            vehicles.append(vehicle)

    return vehicles


def upsert_vehicle(db, vehicle_data: Dict) -> tuple:
    """
    Upsert vehicle and dealer inventory to database.
    Returns (is_new_vin, is_new_inventory, price_updated)
    """
    try:
        # Step 1: Upsert Vehicle record
        vehicle = db.query(Vehicle).filter(Vehicle.vin == vehicle_data['vin']).first()

        is_new_vin = False
        if not vehicle:
            # Create new vehicle
            vehicle = Vehicle(
                vin=vehicle_data['vin'],
                year=vehicle_data.get('year', 2025),
                make='Toyota',
                model='Land Cruiser',
                trim=vehicle_data.get('trim'),
                exterior_color=vehicle_data.get('exterior_color'),
                interior_color=vehicle_data.get('interior_color'),
                msrp=Decimal(str(vehicle_data.get('msrp', vehicle_data.get('total_srp', 0)))),
            )
            db.add(vehicle)
            db.flush()  # Flush to get the VIN persisted
            is_new_vin = True
        else:
            # Update vehicle if needed
            if vehicle_data.get('trim') and not vehicle.trim:
                vehicle.trim = vehicle_data['trim']
            if vehicle_data.get('exterior_color') and not vehicle.exterior_color:
                vehicle.exterior_color = vehicle_data['exterior_color']
            if vehicle_data.get('interior_color') and not vehicle.interior_color:
                vehicle.interior_color = vehicle_data['interior_color']

        # Step 2: Upsert DealerInventory record
        inventory = db.query(DealerInventory).filter(
            DealerInventory.dealer_id == vehicle_data['dealer_id'],
            DealerInventory.vin == vehicle_data['vin']
        ).first()

        is_new_inventory = False
        price_updated = False

        if not inventory:
            # Create new inventory entry
            inventory = DealerInventory(
                dealer_id=vehicle_data['dealer_id'],
                vin=vehicle_data['vin'],
                stock_number=vehicle_data.get('stock'),
                status=_parse_status(vehicle_data.get('status', 'Available')),
                advertised_price=Decimal(str(vehicle_data.get('total_price', 0))),
                internet_price=Decimal(str(vehicle_data.get('internet_price', 0))) if 'internet_price' in vehicle_data else None,
                dealer_discount=Decimal(str(vehicle_data.get('dealer_discount', 0))) if 'dealer_discount' in vehicle_data else None,
                first_seen_date=datetime.now(),
                last_seen_date=datetime.now(),
                last_price_update=datetime.now()
            )
            db.add(inventory)
            is_new_inventory = True
        else:
            # Update existing inventory
            new_price = Decimal(str(vehicle_data.get('total_price', 0)))
            if inventory.advertised_price != new_price:
                inventory.advertised_price = new_price
                inventory.last_price_update = datetime.now()
                price_updated = True

            # Update other fields
            inventory.last_seen_date = datetime.now()
            if vehicle_data.get('stock'):
                inventory.stock_number = vehicle_data['stock']
            if vehicle_data.get('status'):
                inventory.status = _parse_status(vehicle_data['status'])
            if 'dealer_discount' in vehicle_data:
                inventory.dealer_discount = Decimal(str(vehicle_data['dealer_discount']))

        # Calculate price deltas
        inventory.calculate_price_deltas()

        db.commit()
        return is_new_vin, is_new_inventory, price_updated

    except Exception as e:
        db.rollback()
        print(f"  ❌ Error upserting VIN {vehicle_data['vin']}: {str(e)}")
        import traceback
        traceback.print_exc()
        return False, False, False


def _parse_status(status_str: str) -> InventoryStatus:
    """Parse status string to InventoryStatus enum."""
    status_map = {
        'in stock': InventoryStatus.AVAILABLE,
        'available': InventoryStatus.AVAILABLE,
        'in transit': InventoryStatus.IN_TRANSIT,
        'in production': InventoryStatus.IN_TRANSIT,
        'on order': InventoryStatus.IN_TRANSIT,
        'sold': InventoryStatus.SOLD,
        'pending': InventoryStatus.PENDING,
    }
    return status_map.get(status_str.lower(), InventoryStatus.AVAILABLE)


def process_dealer_scrape(dealer_info: Dict, markdown: str, db) -> Dict:
    """Process a single dealer's scraped markdown."""
    result = {
        'dealer_name': dealer_info['dealer_name'],
        'dealer_code': dealer_info['dealer_code'],
        'backend_type': dealer_info['backend_type'],
        'land_cruisers_found': 0,
        'new_vins': 0,
        'new_inventory': 0,
        'prices_updated': 0,
        'vehicles': []
    }

    # Parse vehicles
    vehicles = parse_land_cruiser_inventory(
        markdown,
        dealer_info['dealer_id'],
        dealer_info['dealer_code']
    )

    result['land_cruisers_found'] = len(vehicles)

    # Upsert each vehicle
    for vehicle_data in vehicles:
        is_new_vin, is_new_inventory, price_updated = upsert_vehicle(db, vehicle_data)

        if is_new_vin:
            result['new_vins'] += 1
        if is_new_inventory:
            result['new_inventory'] += 1
        if price_updated:
            result['prices_updated'] += 1

        result['vehicles'].append({
            'vin': vehicle_data['vin'],
            'year': vehicle_data.get('year'),
            'trim': vehicle_data.get('trim'),
            'price': vehicle_data.get('total_price'),
            'status': vehicle_data.get('status'),
            'is_new_vin': is_new_vin,
            'is_new_inventory': is_new_inventory,
            'price_updated': price_updated
        })

    return result


if __name__ == "__main__":
    print("This script is meant to be imported and used by the scraping process.")
    print("Use run_land_cruiser_scrape.py for the main scraping workflow.")
