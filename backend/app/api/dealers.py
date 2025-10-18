"""Dealers API endpoints."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.database import get_db
from app.models import Dealer, DealerInventory
from app.schemas.dealer import (
    DealerCreate,
    DealerUpdate,
    DealerResponse,
    DealerListResponse
)

router = APIRouter()


@router.get("/", response_model=DealerListResponse)
async def get_dealers(
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
    backend_type: Optional[str] = None,
):
    """Get list of dealers with pagination."""
    query = db.query(Dealer)

    # Apply filters
    if search:
        query = query.filter(
            (Dealer.name.ilike(f"%{search}%")) |
            (Dealer.code.ilike(f"%{search}%")) |
            (Dealer.city.ilike(f"%{search}%"))
        )
    if is_active is not None:
        query = query.filter(Dealer.is_active == is_active)
    if backend_type:
        query = query.filter(Dealer.backend_type == backend_type)

    # Get total count
    total = query.count()

    # Apply pagination
    offset = (page - 1) * page_size
    dealers = query.offset(offset).limit(page_size).all()

    # Get inventory counts for each dealer
    items = []
    for dealer in dealers:
        inventory_count = db.query(func.count(DealerInventory.id)).filter(
            DealerInventory.dealer_id == dealer.id
        ).scalar()

        dealer_response = DealerResponse(
            **dealer.__dict__,
            inventory_count=inventory_count
        )
        items.append(dealer_response)

    return DealerListResponse(
        total=total,
        items=items,
        page=page,
        page_size=page_size
    )


@router.get("/{dealer_id}", response_model=DealerResponse)
async def get_dealer(
    dealer_id: int,
    db: Session = Depends(get_db)
):
    """Get a specific dealer by ID."""
    dealer = db.query(Dealer).filter(Dealer.id == dealer_id).first()
    if not dealer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dealer with ID {dealer_id} not found"
        )

    inventory_count = db.query(func.count(DealerInventory.id)).filter(
        DealerInventory.dealer_id == dealer.id
    ).scalar()

    return DealerResponse(
        **dealer.__dict__,
        inventory_count=inventory_count
    )


@router.post("/", response_model=DealerResponse, status_code=status.HTTP_201_CREATED)
async def create_dealer(
    dealer: DealerCreate,
    db: Session = Depends(get_db)
):
    """Create a new dealer."""
    # Check if dealer code already exists
    existing = db.query(Dealer).filter(Dealer.code == dealer.code).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Dealer with code '{dealer.code}' already exists"
        )

    db_dealer = Dealer(**dealer.dict())
    db.add(db_dealer)
    db.commit()
    db.refresh(db_dealer)

    return DealerResponse(
        **db_dealer.__dict__,
        inventory_count=0
    )


@router.patch("/{dealer_id}", response_model=DealerResponse)
async def update_dealer(
    dealer_id: int,
    dealer_update: DealerUpdate,
    db: Session = Depends(get_db)
):
    """Update a dealer."""
    dealer = db.query(Dealer).filter(Dealer.id == dealer_id).first()
    if not dealer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dealer with ID {dealer_id} not found"
        )

    # Update only provided fields
    update_data = dealer_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(dealer, field, value)

    db.commit()
    db.refresh(dealer)

    inventory_count = db.query(func.count(DealerInventory.id)).filter(
        DealerInventory.dealer_id == dealer.id
    ).scalar()

    return DealerResponse(
        **dealer.__dict__,
        inventory_count=inventory_count
    )


@router.delete("/{dealer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dealer(
    dealer_id: int,
    db: Session = Depends(get_db)
):
    """Delete a dealer."""
    dealer = db.query(Dealer).filter(Dealer.id == dealer_id).first()
    if not dealer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dealer with ID {dealer_id} not found"
        )

    db.delete(dealer)
    db.commit()
    return None


@router.get("/{dealer_id}/inventory-stats")
async def get_dealer_inventory_stats(
    dealer_id: int,
    db: Session = Depends(get_db)
):
    """Get inventory statistics for a dealer."""
    dealer = db.query(Dealer).filter(Dealer.id == dealer_id).first()
    if not dealer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dealer with ID {dealer_id} not found"
        )

    stats = db.query(
        func.count(DealerInventory.id).label("total_vehicles"),
        func.avg(DealerInventory.advertised_price).label("avg_price"),
        func.min(DealerInventory.advertised_price).label("min_price"),
        func.max(DealerInventory.advertised_price).label("max_price"),
        func.avg(DealerInventory.days_in_stock).label("avg_days_in_stock"),
    ).filter(DealerInventory.dealer_id == dealer_id).first()

    return {
        "dealer_id": dealer_id,
        "dealer_name": dealer.name,
        "total_vehicles": stats.total_vehicles or 0,
        "avg_price": float(stats.avg_price) if stats.avg_price else None,
        "min_price": float(stats.min_price) if stats.min_price else None,
        "max_price": float(stats.max_price) if stats.max_price else None,
        "avg_days_in_stock": float(stats.avg_days_in_stock) if stats.avg_days_in_stock else None,
    }