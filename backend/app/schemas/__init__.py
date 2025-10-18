"""API schemas."""
from app.schemas.dealer import (
    DealerBase,
    DealerCreate,
    DealerUpdate,
    DealerInDB,
    DealerResponse,
    DealerListResponse,
)
from app.schemas.vehicle import (
    VehicleBase,
    VehicleCreate,
    VehicleUpdate,
    VehicleInDB,
    VehicleResponse,
    VehicleListResponse,
    VehicleSearchParams,
)
from app.schemas.inventory import (
    InventoryBase,
    InventoryCreate,
    InventoryUpdate,
    InventoryInDB,
    InventoryWithDetails,
    InventoryResponse,
    InventoryListResponse,
    PriceDelta,
    InventorySearchParams,
)

__all__ = [
    # Dealer schemas
    "DealerBase",
    "DealerCreate",
    "DealerUpdate",
    "DealerInDB",
    "DealerResponse",
    "DealerListResponse",
    # Vehicle schemas
    "VehicleBase",
    "VehicleCreate",
    "VehicleUpdate",
    "VehicleInDB",
    "VehicleResponse",
    "VehicleListResponse",
    "VehicleSearchParams",
    # Inventory schemas
    "InventoryBase",
    "InventoryCreate",
    "InventoryUpdate",
    "InventoryInDB",
    "InventoryWithDetails",
    "InventoryResponse",
    "InventoryListResponse",
    "PriceDelta",
    "InventorySearchParams",
]