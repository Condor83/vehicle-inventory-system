"""Scraping log model definitions."""
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Boolean, Text, Enum as SQLEnum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import enum

from app.core.database import Base


class ScrapingStatus(enum.Enum):
    """Enum for scraping job status."""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"  # Some items scraped successfully
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"


class ScrapingType(enum.Enum):
    """Enum for scraping type."""
    INVENTORY_LIST = "inventory_list"  # Model/inventory listing pages
    VEHICLE_DETAIL = "vehicle_detail"  # Individual vehicle pages
    FULL_SITE = "full_site"  # Complete site scraping
    PRICE_CHECK = "price_check"  # Quick price update only


class ScrapingLog(Base):
    """Scraping log model for tracking scraping jobs."""

    __tablename__ = "scraping_logs"

    id = Column(Integer, primary_key=True, index=True)
    dealer_id = Column(Integer, ForeignKey("dealers.id", ondelete="CASCADE"), nullable=False, index=True)

    # Job details
    job_id = Column(String(100), unique=True, index=True)  # Celery task ID
    scraping_type = Column(SQLEnum(ScrapingType), nullable=False)
    status = Column(SQLEnum(ScrapingStatus), default=ScrapingStatus.PENDING, nullable=False, index=True)

    # Target information
    target_url = Column(Text)
    target_make = Column(String(100))  # If scraping specific make
    target_model = Column(String(100))  # If scraping specific model
    target_vin = Column(String(17))  # If scraping specific vehicle

    # Results
    vehicles_found = Column(Integer, default=0)
    vehicles_updated = Column(Integer, default=0)
    vehicles_added = Column(Integer, default=0)
    vehicles_removed = Column(Integer, default=0)
    prices_updated = Column(Integer, default=0)

    # Performance metrics
    duration_seconds = Column(Integer)  # Total execution time
    pages_scraped = Column(Integer, default=0)
    requests_made = Column(Integer, default=0)
    bytes_downloaded = Column(Integer)

    # Error handling
    error_message = Column(Text)
    error_count = Column(Integer, default=0)
    retry_count = Column(Integer, default=0)

    # Response data
    response_status_code = Column(Integer)
    response_headers = Column(Text)  # JSON string

    # Firecrawl specific
    firecrawl_job_id = Column(String(255))
    firecrawl_credits_used = Column(Integer)

    # Timestamps
    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    dealer = relationship("Dealer", back_populates="scraping_logs")

    def calculate_duration(self):
        """Calculate and set duration in seconds."""
        if self.started_at and self.completed_at:
            delta = self.completed_at - self.started_at
            self.duration_seconds = int(delta.total_seconds())

    def __repr__(self):
        return f"<ScrapingLog(id={self.id}, dealer_id={self.dealer_id}, status={self.status.value}, type={self.scraping_type.value})>"