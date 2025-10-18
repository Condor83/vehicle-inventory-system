"""Dealer model definitions."""
from sqlalchemy import Column, String, Integer, DateTime, JSON, Text, Boolean
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class Dealer(Base):
    """Dealer model for storing dealership information."""

    __tablename__ = "dealers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    code = Column(String(100), unique=True, nullable=False, index=True)  # Unique dealer identifier
    homepage_url = Column(Text, nullable=False)
    backend_type = Column(String(100))  # e.g., 'CDK', 'DealerInspire', 'Custom'

    # Scraping configuration
    scraping_config = Column(JSON, default={})  # Stores URL patterns, selectors, etc.
    inventory_url_template = Column(Text)  # Template for inventory pages
    vehicle_url_template = Column(Text)  # Template for individual vehicle pages

    # Contact information
    address = Column(Text)
    city = Column(String(100))
    state = Column(String(50))
    zip_code = Column(String(20))
    phone = Column(String(50))
    email = Column(String(255))

    # Status fields
    is_active = Column(Boolean, default=True)
    last_scraped_at = Column(DateTime(timezone=True))
    scraping_enabled = Column(Boolean, default=True)

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    inventory = relationship("DealerInventory", back_populates="dealer", cascade="all, delete-orphan")
    scraping_logs = relationship("ScrapingLog", back_populates="dealer", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Dealer(id={self.id}, name='{self.name}', code='{self.code}')>"