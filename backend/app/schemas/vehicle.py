"""Vehicle schemas for API validation."""
from typing import Optional, List
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, validator


class VehicleBase(BaseModel):
    """Base vehicle schema."""
    vin: str = Field(..., min_length=17, max_length=17, pattern="^[A-HJ-NPR-Z0-9]{17}$")
    make: str = Field(..., min_length=1, max_length=100)
    model: str = Field(..., min_length=1, max_length=100)
    year: int = Field(..., ge=1900, le=2100)
    trim: Optional[str] = Field(None, max_length=100)
    body_style: Optional[str] = Field(None, max_length=50)
    engine: Optional[str] = Field(None, max_length=255)
    transmission: Optional[str] = Field(None, max_length=100)
    drivetrain: Optional[str] = Field(None, max_length=50)
    fuel_type: Optional[str] = Field(None, max_length=50)
    exterior_color: Optional[str] = Field(None, max_length=100)
    interior_color: Optional[str] = Field(None, max_length=100)
    msrp: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    invoice_price: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    mileage: Optional[int] = Field(None, ge=0)
    mpg_city: Optional[int] = Field(None, ge=0)
    mpg_highway: Optional[int] = Field(None, ge=0)
    features: Optional[str] = None

    @validator('vin')
    def validate_vin(cls, v):
        """Validate VIN format."""
        if v:
            v = v.upper()
            # Basic VIN validation - excludes I, O, Q
            invalid_chars = ['I', 'O', 'Q']
            if any(char in v for char in invalid_chars):
                raise ValueError('VIN contains invalid characters (I, O, or Q)')
        return v


class VehicleCreate(VehicleBase):
    """Schema for creating a vehicle."""
    pass


class VehicleUpdate(BaseModel):
    """Schema for updating a vehicle."""
    make: Optional[str] = Field(None, min_length=1, max_length=100)
    model: Optional[str] = Field(None, min_length=1, max_length=100)
    year: Optional[int] = Field(None, ge=1900, le=2100)
    trim: Optional[str] = Field(None, max_length=100)
    body_style: Optional[str] = Field(None, max_length=50)
    engine: Optional[str] = Field(None, max_length=255)
    transmission: Optional[str] = Field(None, max_length=100)
    drivetrain: Optional[str] = Field(None, max_length=50)
    fuel_type: Optional[str] = Field(None, max_length=50)
    exterior_color: Optional[str] = Field(None, max_length=100)
    interior_color: Optional[str] = Field(None, max_length=100)
    msrp: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    invoice_price: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    mileage: Optional[int] = Field(None, ge=0)
    mpg_city: Optional[int] = Field(None, ge=0)
    mpg_highway: Optional[int] = Field(None, ge=0)
    features: Optional[str] = None


class VehicleInDB(VehicleBase):
    """Schema for vehicle in database."""
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class VehicleResponse(VehicleInDB):
    """Schema for vehicle API response."""
    available_at_dealers: Optional[List[str]] = []
    lowest_price: Optional[Decimal] = None
    highest_price: Optional[Decimal] = None
    average_price: Optional[Decimal] = None


class VehicleListResponse(BaseModel):
    """Schema for vehicle list response."""
    total: int
    items: List[VehicleResponse]
    page: int
    page_size: int


class VehicleSearchParams(BaseModel):
    """Schema for vehicle search parameters."""
    make: Optional[str] = None
    model: Optional[str] = None
    year_min: Optional[int] = None
    year_max: Optional[int] = None
    price_min: Optional[Decimal] = None
    price_max: Optional[Decimal] = None
    body_style: Optional[str] = None
    fuel_type: Optional[str] = None
    dealer_id: Optional[int] = None
    in_stock_only: bool = True