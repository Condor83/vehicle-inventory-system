"""Vehicle model definitions."""
from sqlalchemy import Column, String, Integer, DateTime, Numeric, Text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class Vehicle(Base):
    """Vehicle model for storing vehicle information."""

    __tablename__ = "vehicles"

    vin = Column(String(17), primary_key=True, index=True)  # VIN as primary key
    make = Column(String(100), nullable=False, index=True)
    model = Column(String(100), nullable=False, index=True)
    year = Column(Integer, nullable=False, index=True)
    trim = Column(String(100))

    # Vehicle details
    body_style = Column(String(50))  # Sedan, SUV, Truck, etc.
    engine = Column(String(255))
    transmission = Column(String(100))
    drivetrain = Column(String(50))  # FWD, RWD, AWD, 4WD
    fuel_type = Column(String(50))

    # Colors
    exterior_color = Column(String(100))
    interior_color = Column(String(100))

    # Pricing
    msrp = Column(Numeric(10, 2))  # Manufacturer's Suggested Retail Price
    invoice_price = Column(Numeric(10, 2))  # Dealer invoice price

    # Additional details
    mileage = Column(Integer)
    mpg_city = Column(Integer)
    mpg_highway = Column(Integer)
    features = Column(Text)  # JSON string or comma-separated list

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    inventory_items = relationship("DealerInventory", back_populates="vehicle", cascade="all, delete-orphan")
    price_history = relationship("PriceHistory", back_populates="vehicle", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Vehicle(vin='{self.vin}', make='{self.make}', model='{self.model}', year={self.year})>"