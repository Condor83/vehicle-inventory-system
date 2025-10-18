"""Inventory model definitions."""
from sqlalchemy import Column, String, Integer, DateTime, Numeric, ForeignKey, Boolean, Text, Enum as SQLEnum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class InventoryStatus(enum.Enum):
    """Enum for inventory status."""
    AVAILABLE = "available"
    SOLD = "sold"
    PENDING = "pending"
    IN_TRANSIT = "in_transit"
    HOLD = "hold"
    REMOVED = "removed"


class DealerInventory(Base):
    """Dealer inventory model linking vehicles to dealers."""

    __tablename__ = "dealer_inventory"

    id = Column(Integer, primary_key=True, index=True)
    dealer_id = Column(Integer, ForeignKey("dealers.id", ondelete="CASCADE"), nullable=False, index=True)
    vin = Column(String(17), ForeignKey("vehicles.vin", ondelete="CASCADE"), nullable=False, index=True)

    # Inventory details
    stock_number = Column(String(100), index=True)  # Dealer's stock number
    status = Column(SQLEnum(InventoryStatus), default=InventoryStatus.AVAILABLE, nullable=False)
    location = Column(String(255))  # Location within dealership

    # Pricing information
    advertised_price = Column(Numeric(10, 2))  # Current advertised price
    internet_price = Column(Numeric(10, 2))  # Special internet pricing
    special_price = Column(Numeric(10, 2))  # Any special promotional price
    dealer_discount = Column(Numeric(10, 2))  # Discount offered by dealer
    manufacturer_rebates = Column(Numeric(10, 2))  # Manufacturer rebates

    # Calculated fields
    price_delta_msrp = Column(Numeric(10, 2))  # Difference from MSRP
    price_delta_invoice = Column(Numeric(10, 2))  # Difference from invoice

    # Additional offers
    special_offers = Column(Text)  # JSON string of special offers
    financing_offers = Column(Text)  # JSON string of financing offers
    lease_offers = Column(Text)  # JSON string of lease offers

    # URLs
    vehicle_url = Column(Text)  # Direct URL to vehicle on dealer website
    image_urls = Column(Text)  # JSON array of image URLs

    # Tracking fields
    days_in_stock = Column(Integer, default=0)
    first_seen_date = Column(DateTime(timezone=True), server_default=func.now())
    last_seen_date = Column(DateTime(timezone=True), server_default=func.now())
    last_price_update = Column(DateTime(timezone=True))

    # Flags
    is_certified = Column(Boolean, default=False)  # Certified Pre-Owned
    is_featured = Column(Boolean, default=False)  # Featured vehicle
    has_photos = Column(Boolean, default=False)

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    dealer = relationship("Dealer", back_populates="inventory")
    vehicle = relationship("Vehicle", back_populates="inventory_items")

    def calculate_price_deltas(self):
        """Calculate price deltas from MSRP and invoice."""
        if self.advertised_price and self.vehicle:
            if self.vehicle.msrp:
                self.price_delta_msrp = self.advertised_price - self.vehicle.msrp
            if self.vehicle.invoice_price:
                self.price_delta_invoice = self.advertised_price - self.vehicle.invoice_price

    def __repr__(self):
        return f"<DealerInventory(id={self.id}, dealer_id={self.dealer_id}, vin='{self.vin}', status={self.status.value})>"