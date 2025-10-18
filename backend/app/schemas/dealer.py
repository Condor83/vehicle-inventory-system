"""Dealer schemas for API validation."""
from typing import Optional, Dict, Any, List
from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl


class DealerBase(BaseModel):
    """Base dealer schema."""
    name: str = Field(..., min_length=1, max_length=255)
    code: str = Field(..., min_length=1, max_length=100)
    homepage_url: str
    backend_type: Optional[str] = Field(None, max_length=100)
    address: Optional[str] = None
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=50)
    zip_code: Optional[str] = Field(None, max_length=20)
    phone: Optional[str] = Field(None, max_length=50)
    email: Optional[str] = Field(None, max_length=255)
    is_active: bool = True
    scraping_enabled: bool = True


class DealerCreate(DealerBase):
    """Schema for creating a dealer."""
    scraping_config: Optional[Dict[str, Any]] = {}
    inventory_url_template: Optional[str] = None
    vehicle_url_template: Optional[str] = None


class DealerUpdate(BaseModel):
    """Schema for updating a dealer."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    homepage_url: Optional[str] = None
    backend_type: Optional[str] = Field(None, max_length=100)
    scraping_config: Optional[Dict[str, Any]] = None
    inventory_url_template: Optional[str] = None
    vehicle_url_template: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=50)
    zip_code: Optional[str] = Field(None, max_length=20)
    phone: Optional[str] = Field(None, max_length=50)
    email: Optional[str] = Field(None, max_length=255)
    is_active: Optional[bool] = None
    scraping_enabled: Optional[bool] = None


class DealerInDB(DealerBase):
    """Schema for dealer in database."""
    id: int
    scraping_config: Dict[str, Any]
    inventory_url_template: Optional[str]
    vehicle_url_template: Optional[str]
    last_scraped_at: Optional[datetime]
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class DealerResponse(DealerInDB):
    """Schema for dealer API response."""
    inventory_count: Optional[int] = 0
    last_scraping_status: Optional[str] = None


class DealerListResponse(BaseModel):
    """Schema for dealer list response."""
    total: int
    items: List[DealerResponse]
    page: int
    page_size: int