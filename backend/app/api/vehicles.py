"""Vehicles API endpoints."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
from decimal import Decimal

from app.core.database import get_db
from app.models import Vehicle, DealerInventory, Dealer
from app.schemas.vehicle import (
    VehicleCreate,
    VehicleUpdate,
    VehicleResponse,
    VehicleListResponse,
    VehicleSearchParams
)

router = APIRouter()


@router.get("/", response_model=VehicleListResponse)
async def get_vehicles(
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    search: Optional[str] = None,
    make: Optional[str] = None,
    model: Optional[str] = None,
    year_min: Optional[int] = None,
    year_max: Optional[int] = None,
    body_style: Optional[str] = None,
    fuel_type: Optional[str] = None,
):
    """Get list of vehicles with pagination and filters."""
    query = db.query(Vehicle)

    # Apply filters
    if search:
        query = query.filter(
            (Vehicle.vin.ilike(f"%{search}%")) |
            (Vehicle.make.ilike(f"%{search}%")) |
            (Vehicle.model.ilike(f"%{search}%"))
        )
    if make:
        query = query.filter(Vehicle.make.ilike(f"%{make}%"))
    if model:
        query = query.filter(Vehicle.model.ilike(f"%{model}%"))
    if year_min:
        query = query.filter(Vehicle.year >= year_min)
    if year_max:
        query = query.filter(Vehicle.year <= year_max)
    if body_style:
        query = query.filter(Vehicle.body_style == body_style)
    if fuel_type:
        query = query.filter(Vehicle.fuel_type == fuel_type)

    # Get total count
    total = query.count()

    # Apply pagination
    offset = (page - 1) * page_size
    vehicles = query.offset(offset).limit(page_size).all()

    # Get additional info for each vehicle
    items = []
    for vehicle in vehicles:
        # Get pricing info from inventory
        pricing_info = db.query(
            func.min(DealerInventory.advertised_price).label("lowest_price"),
            func.max(DealerInventory.advertised_price).label("highest_price"),
            func.avg(DealerInventory.advertised_price).label("average_price"),
        ).filter(DealerInventory.vin == vehicle.vin).first()

        # Get dealer names where available
        dealers = db.query(Dealer.name).join(DealerInventory).filter(
            DealerInventory.vin == vehicle.vin
        ).all()
        dealer_names = [d.name for d in dealers]

        vehicle_response = VehicleResponse(
            **vehicle.__dict__,
            available_at_dealers=dealer_names,
            lowest_price=pricing_info.lowest_price,
            highest_price=pricing_info.highest_price,
            average_price=pricing_info.average_price
        )
        items.append(vehicle_response)

    return VehicleListResponse(
        total=total,
        items=items,
        page=page,
        page_size=page_size
    )


@router.get("/{vin}", response_model=VehicleResponse)
async def get_vehicle(
    vin: str,
    db: Session = Depends(get_db)
):
    """Get a specific vehicle by VIN."""
    vehicle = db.query(Vehicle).filter(Vehicle.vin == vin.upper()).first()
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle with VIN {vin} not found"
        )

    # Get pricing info
    pricing_info = db.query(
        func.min(DealerInventory.advertised_price).label("lowest_price"),
        func.max(DealerInventory.advertised_price).label("highest_price"),
        func.avg(DealerInventory.advertised_price).label("average_price"),
    ).filter(DealerInventory.vin == vehicle.vin).first()

    # Get dealer names
    dealers = db.query(Dealer.name).join(DealerInventory).filter(
        DealerInventory.vin == vehicle.vin
    ).all()
    dealer_names = [d.name for d in dealers]

    return VehicleResponse(
        **vehicle.__dict__,
        available_at_dealers=dealer_names,
        lowest_price=pricing_info.lowest_price,
        highest_price=pricing_info.highest_price,
        average_price=pricing_info.average_price
    )


@router.post("/", response_model=VehicleResponse, status_code=status.HTTP_201_CREATED)
async def create_vehicle(
    vehicle: VehicleCreate,
    db: Session = Depends(get_db)
):
    """Create a new vehicle."""
    # Normalize VIN to uppercase
    vehicle.vin = vehicle.vin.upper()

    # Check if VIN already exists
    existing = db.query(Vehicle).filter(Vehicle.vin == vehicle.vin).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Vehicle with VIN {vehicle.vin} already exists"
        )

    db_vehicle = Vehicle(**vehicle.dict())
    db.add(db_vehicle)
    db.commit()
    db.refresh(db_vehicle)

    return VehicleResponse(
        **db_vehicle.__dict__,
        available_at_dealers=[],
        lowest_price=None,
        highest_price=None,
        average_price=None
    )


@router.patch("/{vin}", response_model=VehicleResponse)
async def update_vehicle(
    vin: str,
    vehicle_update: VehicleUpdate,
    db: Session = Depends(get_db)
):
    """Update a vehicle."""
    vehicle = db.query(Vehicle).filter(Vehicle.vin == vin.upper()).first()
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle with VIN {vin} not found"
        )

    # Update only provided fields
    update_data = vehicle_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(vehicle, field, value)

    db.commit()
    db.refresh(vehicle)

    # Get pricing info
    pricing_info = db.query(
        func.min(DealerInventory.advertised_price).label("lowest_price"),
        func.max(DealerInventory.advertised_price).label("highest_price"),
        func.avg(DealerInventory.advertised_price).label("average_price"),
    ).filter(DealerInventory.vin == vehicle.vin).first()

    # Get dealer names
    dealers = db.query(Dealer.name).join(DealerInventory).filter(
        DealerInventory.vin == vehicle.vin
    ).all()
    dealer_names = [d.name for d in dealers]

    return VehicleResponse(
        **vehicle.__dict__,
        available_at_dealers=dealer_names,
        lowest_price=pricing_info.lowest_price,
        highest_price=pricing_info.highest_price,
        average_price=pricing_info.average_price
    )


@router.delete("/{vin}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_vehicle(
    vin: str,
    db: Session = Depends(get_db)
):
    """Delete a vehicle."""
    vehicle = db.query(Vehicle).filter(Vehicle.vin == vin.upper()).first()
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vehicle with VIN {vin} not found"
        )

    db.delete(vehicle)
    db.commit()
    return None


@router.post("/search", response_model=VehicleListResponse)
async def search_vehicles(
    search_params: VehicleSearchParams,
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    """Advanced vehicle search."""
    query = db.query(Vehicle)

    # If searching for in-stock only, join with inventory
    if search_params.in_stock_only or search_params.dealer_id:
        query = query.join(DealerInventory)
        if search_params.dealer_id:
            query = query.filter(DealerInventory.dealer_id == search_params.dealer_id)

    # Apply filters
    if search_params.make:
        query = query.filter(Vehicle.make.ilike(f"%{search_params.make}%"))
    if search_params.model:
        query = query.filter(Vehicle.model.ilike(f"%{search_params.model}%"))
    if search_params.year_min:
        query = query.filter(Vehicle.year >= search_params.year_min)
    if search_params.year_max:
        query = query.filter(Vehicle.year <= search_params.year_max)
    if search_params.body_style:
        query = query.filter(Vehicle.body_style == search_params.body_style)
    if search_params.fuel_type:
        query = query.filter(Vehicle.fuel_type == search_params.fuel_type)

    # Apply price filters (requires inventory join)
    if search_params.price_min or search_params.price_max:
        if not (search_params.in_stock_only or search_params.dealer_id):
            query = query.join(DealerInventory)
        if search_params.price_min:
            query = query.filter(DealerInventory.advertised_price >= search_params.price_min)
        if search_params.price_max:
            query = query.filter(DealerInventory.advertised_price <= search_params.price_max)

    # Make query distinct to avoid duplicates from joins
    query = query.distinct()

    # Get total count
    total = query.count()

    # Apply pagination
    offset = (page - 1) * page_size
    vehicles = query.offset(offset).limit(page_size).all()

    # Build response items
    items = []
    for vehicle in vehicles:
        # Get pricing info
        pricing_info = db.query(
            func.min(DealerInventory.advertised_price).label("lowest_price"),
            func.max(DealerInventory.advertised_price).label("highest_price"),
            func.avg(DealerInventory.advertised_price).label("average_price"),
        ).filter(DealerInventory.vin == vehicle.vin).first()

        # Get dealer names
        dealers = db.query(Dealer.name).join(DealerInventory).filter(
            DealerInventory.vin == vehicle.vin
        ).all()
        dealer_names = [d.name for d in dealers]

        vehicle_response = VehicleResponse(
            **vehicle.__dict__,
            available_at_dealers=dealer_names,
            lowest_price=pricing_info.lowest_price,
            highest_price=pricing_info.highest_price,
            average_price=pricing_info.average_price
        )
        items.append(vehicle_response)

    return VehicleListResponse(
        total=total,
        items=items,
        page=page,
        page_size=page_size
    )