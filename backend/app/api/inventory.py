"""Inventory API endpoints."""
from typing import List, Optional
from datetime import datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func, and_, or_, case

from app.core.database import get_db
from app.models import DealerInventory, Vehicle, Dealer, PriceHistory, InventoryStatus
from app.schemas.inventory import (
    InventoryCreate,
    InventoryUpdate,
    InventoryResponse,
    InventoryListResponse,
    PriceDelta,
    InventorySearchParams,
    InventoryWithDetails
)

router = APIRouter()


@router.get("/", response_model=InventoryListResponse)
async def get_inventory(
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    dealer_id: Optional[int] = None,
    vin: Optional[str] = None,
    status: Optional[InventoryStatus] = None,
    has_special_pricing: bool = False,
):
    """Get inventory list with filters and pagination."""
    query = db.query(
        DealerInventory,
        Vehicle.make,
        Vehicle.model,
        Vehicle.year,
        Vehicle.trim,
        Vehicle.msrp,
        Dealer.name.label("dealer_name"),
        Dealer.code.label("dealer_code")
    ).join(Vehicle).join(Dealer)

    # Apply filters
    if dealer_id:
        query = query.filter(DealerInventory.dealer_id == dealer_id)
    if vin:
        query = query.filter(DealerInventory.vin == vin.upper())
    if status:
        query = query.filter(DealerInventory.status == status)
    if has_special_pricing:
        query = query.filter(
            or_(
                DealerInventory.special_price.isnot(None),
                DealerInventory.dealer_discount > 0,
                DealerInventory.manufacturer_rebates > 0
            )
        )

    # Get total count
    total = query.count()

    # Apply pagination
    offset = (page - 1) * page_size
    results = query.offset(offset).limit(page_size).all()

    # Build response items
    items = []
    for row in results:
        inventory, make, model, year, trim, msrp, dealer_name, dealer_code = row

        # Get price history (last 5 entries)
        price_history = db.query(PriceHistory).filter(
            and_(
                PriceHistory.vin == inventory.vin,
                PriceHistory.dealer_id == inventory.dealer_id
            )
        ).order_by(PriceHistory.recorded_at.desc()).limit(5).all()

        price_history_data = [
            {
                "date": ph.recorded_at.isoformat(),
                "price": float(ph.advertised_price) if ph.advertised_price else None,
                "change": float(ph.price_change) if ph.price_change else None
            }
            for ph in price_history
        ]

        # Create response with all details
        inventory_dict = inventory.__dict__.copy()
        inventory_dict.update({
            "vehicle_make": make,
            "vehicle_model": model,
            "vehicle_year": year,
            "vehicle_trim": trim,
            "vehicle_msrp": msrp,
            "dealer_name": dealer_name,
            "dealer_code": dealer_code,
            "price_history": price_history_data
        })

        items.append(InventoryResponse(**inventory_dict))

    return InventoryListResponse(
        total=total,
        items=items,
        page=page,
        page_size=page_size
    )


@router.get("/price-deltas", response_model=List[PriceDelta])
async def get_price_deltas(
    db: Session = Depends(get_db),
    dealer_id: Optional[int] = None,
    make: Optional[str] = None,
    model: Optional[str] = None,
    min_delta: Optional[Decimal] = None,
    sort_by: str = Query("delta", regex="^(delta|percentage)$"),
):
    """Get vehicles with significant price deltas from MSRP."""
    query = db.query(
        DealerInventory,
        Vehicle,
        Dealer.name.label("dealer_name")
    ).join(Vehicle).join(Dealer).filter(
        and_(
            DealerInventory.advertised_price.isnot(None),
            Vehicle.msrp.isnot(None),
            DealerInventory.status == InventoryStatus.AVAILABLE
        )
    )

    # Apply filters
    if dealer_id:
        query = query.filter(DealerInventory.dealer_id == dealer_id)
    if make:
        query = query.filter(Vehicle.make.ilike(f"%{make}%"))
    if model:
        query = query.filter(Vehicle.model.ilike(f"%{model}%"))

    results = query.all()

    # Calculate deltas and build response
    price_deltas = []
    for inventory, vehicle, dealer_name in results:
        if vehicle.msrp and inventory.advertised_price:
            delta_from_msrp = inventory.advertised_price - vehicle.msrp
            delta_percentage_msrp = (delta_from_msrp / vehicle.msrp) * 100

            # Apply min_delta filter if specified
            if min_delta and abs(delta_from_msrp) < min_delta:
                continue

            delta_from_invoice = None
            delta_percentage_invoice = None
            if vehicle.invoice_price and inventory.advertised_price:
                delta_from_invoice = inventory.advertised_price - vehicle.invoice_price
                delta_percentage_invoice = (delta_from_invoice / vehicle.invoice_price) * 100

            price_deltas.append(PriceDelta(
                vin=inventory.vin,
                dealer_id=inventory.dealer_id,
                dealer_name=dealer_name,
                advertised_price=inventory.advertised_price,
                msrp=vehicle.msrp,
                invoice_price=vehicle.invoice_price,
                delta_from_msrp=delta_from_msrp,
                delta_from_invoice=delta_from_invoice,
                delta_percentage_msrp=delta_percentage_msrp,
                delta_percentage_invoice=delta_percentage_invoice,
                special_offers=inventory.special_offers,
                last_updated=inventory.updated_at or inventory.created_at
            ))

    # Sort results
    if sort_by == "delta":
        price_deltas.sort(key=lambda x: abs(x.delta_from_msrp or 0), reverse=True)
    else:  # sort_by == "percentage"
        price_deltas.sort(key=lambda x: abs(x.delta_percentage_msrp or 0), reverse=True)

    return price_deltas


@router.get("/{inventory_id}", response_model=InventoryResponse)
async def get_inventory_item(
    inventory_id: int,
    db: Session = Depends(get_db)
):
    """Get a specific inventory item."""
    result = db.query(
        DealerInventory,
        Vehicle.make,
        Vehicle.model,
        Vehicle.year,
        Vehicle.trim,
        Vehicle.msrp,
        Dealer.name.label("dealer_name"),
        Dealer.code.label("dealer_code")
    ).join(Vehicle).join(Dealer).filter(
        DealerInventory.id == inventory_id
    ).first()

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Inventory item with ID {inventory_id} not found"
        )

    inventory, make, model, year, trim, msrp, dealer_name, dealer_code = result

    # Get price history
    price_history = db.query(PriceHistory).filter(
        and_(
            PriceHistory.vin == inventory.vin,
            PriceHistory.dealer_id == inventory.dealer_id
        )
    ).order_by(PriceHistory.recorded_at.desc()).limit(10).all()

    price_history_data = [
        {
            "date": ph.recorded_at.isoformat(),
            "price": float(ph.advertised_price) if ph.advertised_price else None,
            "change": float(ph.price_change) if ph.price_change else None
        }
        for ph in price_history
    ]

    inventory_dict = inventory.__dict__.copy()
    inventory_dict.update({
        "vehicle_make": make,
        "vehicle_model": model,
        "vehicle_year": year,
        "vehicle_trim": trim,
        "vehicle_msrp": msrp,
        "dealer_name": dealer_name,
        "dealer_code": dealer_code,
        "price_history": price_history_data
    })

    return InventoryResponse(**inventory_dict)


@router.post("/", response_model=InventoryResponse, status_code=status.HTTP_201_CREATED)
async def create_inventory_item(
    inventory: InventoryCreate,
    db: Session = Depends(get_db)
):
    """Create a new inventory item."""
    # Normalize VIN
    inventory.vin = inventory.vin.upper()

    # Verify dealer exists
    dealer = db.query(Dealer).filter(Dealer.id == inventory.dealer_id).first()
    if not dealer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dealer with ID {inventory.dealer_id} not found"
        )

    # Verify vehicle exists
    vehicle = db.query(Vehicle).filter(Vehicle.vin == inventory.vin).first()
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle with VIN {inventory.vin} not found"
        )

    # Check if inventory item already exists
    existing = db.query(DealerInventory).filter(
        and_(
            DealerInventory.dealer_id == inventory.dealer_id,
            DealerInventory.vin == inventory.vin
        )
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Inventory item for VIN {inventory.vin} at dealer {inventory.dealer_id} already exists"
        )

    # Create inventory item
    db_inventory = DealerInventory(**inventory.dict())

    # Calculate price deltas
    db_inventory.calculate_price_deltas()

    db.add(db_inventory)
    db.commit()
    db.refresh(db_inventory)

    # Get full details for response
    inventory_dict = db_inventory.__dict__.copy()
    inventory_dict.update({
        "vehicle_make": vehicle.make,
        "vehicle_model": vehicle.model,
        "vehicle_year": vehicle.year,
        "vehicle_trim": vehicle.trim,
        "vehicle_msrp": vehicle.msrp,
        "dealer_name": dealer.name,
        "dealer_code": dealer.code,
        "price_history": []
    })

    return InventoryResponse(**inventory_dict)


@router.patch("/{inventory_id}", response_model=InventoryResponse)
async def update_inventory_item(
    inventory_id: int,
    inventory_update: InventoryUpdate,
    db: Session = Depends(get_db)
):
    """Update an inventory item."""
    # Get inventory item with related data
    result = db.query(
        DealerInventory,
        Vehicle,
        Dealer
    ).join(Vehicle).join(Dealer).filter(
        DealerInventory.id == inventory_id
    ).first()

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Inventory item with ID {inventory_id} not found"
        )

    inventory, vehicle, dealer = result

    # Track price changes for history
    old_price = inventory.advertised_price

    # Update fields
    update_data = inventory_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(inventory, field, value)

    # Recalculate price deltas if price changed
    if "advertised_price" in update_data:
        inventory.calculate_price_deltas()
        inventory.last_price_update = datetime.utcnow()

        # Create price history entry if price changed
        if old_price != inventory.advertised_price:
            price_change = inventory.advertised_price - old_price if old_price else None
            price_change_percentage = (price_change / old_price * 100) if old_price and price_change else None

            history_entry = PriceHistory(
                dealer_id=inventory.dealer_id,
                vin=inventory.vin,
                advertised_price=inventory.advertised_price,
                internet_price=inventory.internet_price,
                special_price=inventory.special_price,
                dealer_discount=inventory.dealer_discount,
                manufacturer_rebates=inventory.manufacturer_rebates,
                price_delta_msrp=inventory.price_delta_msrp,
                price_delta_invoice=inventory.price_delta_invoice,
                previous_price=old_price,
                price_change=price_change,
                price_change_percentage=price_change_percentage,
                special_offers=inventory.special_offers
            )
            db.add(history_entry)

    # Update last seen date
    inventory.last_seen_date = datetime.utcnow()

    db.commit()
    db.refresh(inventory)

    # Build response
    inventory_dict = inventory.__dict__.copy()
    inventory_dict.update({
        "vehicle_make": vehicle.make,
        "vehicle_model": vehicle.model,
        "vehicle_year": vehicle.year,
        "vehicle_trim": vehicle.trim,
        "vehicle_msrp": vehicle.msrp,
        "dealer_name": dealer.name,
        "dealer_code": dealer.code,
        "price_history": []
    })

    return InventoryResponse(**inventory_dict)


@router.delete("/{inventory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_inventory_item(
    inventory_id: int,
    db: Session = Depends(get_db)
):
    """Delete an inventory item."""
    inventory = db.query(DealerInventory).filter(DealerInventory.id == inventory_id).first()
    if not inventory:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Inventory item with ID {inventory_id} not found"
        )

    db.delete(inventory)
    db.commit()
    return None