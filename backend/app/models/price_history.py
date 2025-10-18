"""Price history model definitions."""
from sqlalchemy import Column, String, Integer, DateTime, Numeric, ForeignKey, Text
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class PriceHistory(Base):
    """Price history model for tracking vehicle price changes."""

    __tablename__ = "price_history"

    id = Column(Integer, primary_key=True, index=True)
    dealer_id = Column(Integer, ForeignKey("dealers.id", ondelete="CASCADE"), nullable=False, index=True)
    vin = Column(String(17), ForeignKey("vehicles.vin", ondelete="CASCADE"), nullable=False, index=True)

    # Price snapshot
    advertised_price = Column(Numeric(10, 2))
    internet_price = Column(Numeric(10, 2))
    special_price = Column(Numeric(10, 2))
    dealer_discount = Column(Numeric(10, 2))
    manufacturer_rebates = Column(Numeric(10, 2))

    # Price deltas at time of snapshot
    price_delta_msrp = Column(Numeric(10, 2))
    price_delta_invoice = Column(Numeric(10, 2))

    # Change tracking
    previous_price = Column(Numeric(10, 2))
    price_change = Column(Numeric(10, 2))  # Difference from previous price
    price_change_percentage = Column(Numeric(5, 2))  # Percentage change

    # Context
    special_offers = Column(Text)  # Snapshot of offers at this time
    change_reason = Column(String(255))  # If known (e.g., "End of month sale")

    # Timestamp
    recorded_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    # Relationships
    vehicle = relationship("Vehicle", back_populates="price_history")

    def __repr__(self):
        return f"<PriceHistory(id={self.id}, vin='{self.vin}', price={self.advertised_price}, recorded_at={self.recorded_at})>"