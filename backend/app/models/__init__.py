"""Database models."""
from app.models.dealer import Dealer
from app.models.vehicle import Vehicle
from app.models.inventory import DealerInventory, InventoryStatus
from app.models.price_history import PriceHistory
from app.models.scraping_log import ScrapingLog, ScrapingStatus, ScrapingType

__all__ = [
    "Dealer",
    "Vehicle",
    "DealerInventory",
    "InventoryStatus",
    "PriceHistory",
    "ScrapingLog",
    "ScrapingStatus",
    "ScrapingType",
]