"""Inventory schemas for API validation."""
from typing import Optional, List, Dict, Any
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, validator
from app.models.inventory import InventoryStatus


class InventoryBase(BaseModel):
    """Base inventory schema."""
    dealer_id: int = Field(..., gt=0)
    vin: str = Field(..., min_length=17, max_length=17)
    stock_number: Optional[str] = Field(None, max_length=100)
    status: InventoryStatus = InventoryStatus.AVAILABLE
    location: Optional[str] = Field(None, max_length=255)
    advertised_price: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    internet_price: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    special_price: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    dealer_discount: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    manufacturer_rebates: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    special_offers: Optional[str] = None
    financing_offers: Optional[str] = None
    lease_offers: Optional[str] = None
    vehicle_url: Optional[str] = None
    image_urls: Optional[str] = None
    is_certified: bool = False
    is_featured: bool = False
    has_photos: bool = False


class InventoryCreate(InventoryBase):
    """Schema for creating inventory."""
    pass


class InventoryUpdate(BaseModel):
    """Schema for updating inventory."""
    stock_number: Optional[str] = Field(None, max_length=100)
    status: Optional[InventoryStatus] = None
    location: Optional[str] = Field(None, max_length=255)
    advertised_price: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    internet_price: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    special_price: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    dealer_discount: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    manufacturer_rebates: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    special_offers: Optional[str] = None
    financing_offers: Optional[str] = None
    lease_offers: Optional[str] = None
    vehicle_url: Optional[str] = None
    image_urls: Optional[str] = None
    is_certified: Optional[bool] = None
    is_featured: Optional[bool] = None
    has_photos: Optional[bool] = None


class InventoryInDB(InventoryBase):
    """Schema for inventory in database."""
    id: int
    price_delta_msrp: Optional[Decimal]
    price_delta_invoice: Optional[Decimal]
    days_in_stock: int
    first_seen_date: datetime
    last_seen_date: datetime
    last_price_update: Optional[datetime]
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class InventoryWithDetails(InventoryInDB):
    """Schema for inventory with vehicle and dealer details."""
    vehicle_make: str
    vehicle_model: str
    vehicle_year: int
    vehicle_trim: Optional[str]
    vehicle_msrp: Optional[Decimal]
    dealer_name: str
    dealer_code: str


class InventoryResponse(InventoryWithDetails):
    """Schema for inventory API response."""
    price_history: Optional[List[Dict[str, Any]]] = []


class InventoryListResponse(BaseModel):
    """Schema for inventory list response."""
    total: int
    items: List[InventoryResponse]
    page: int
    page_size: int


class PriceDelta(BaseModel):
    """Schema for price delta information."""
    vin: str
    dealer_id: int
    dealer_name: str
    advertised_price: Decimal
    msrp: Optional[Decimal]
    invoice_price: Optional[Decimal]
    delta_from_msrp: Optional[Decimal]
    delta_from_invoice: Optional[Decimal]
    delta_percentage_msrp: Optional[Decimal]
    delta_percentage_invoice: Optional[Decimal]
    special_offers: Optional[str]
    last_updated: datetime


class InventorySearchParams(BaseModel):
    """Schema for inventory search parameters."""
    dealer_id: Optional[int] = None
    vin: Optional[str] = None
    make: Optional[str] = None
    model: Optional[str] = None
    year_min: Optional[int] = None
    year_max: Optional[int] = None
    price_min: Optional[Decimal] = None
    price_max: Optional[Decimal] = None
    status: Optional[InventoryStatus] = None
    is_certified: Optional[bool] = None
    is_featured: Optional[bool] = None
    has_special_pricing: bool = False
    sort_by: str = "price"  # price, delta, days_in_stock
    sort_order: str = "asc"  # asc, desc