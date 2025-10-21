# Backend Overview

The backend hosts the FastAPI application, scraping services, and support tooling for the Vehicle Inventory & Pricing System.

## Key Components

- `app/main.py` – FastAPI entry point that wires routers, CORS, and lifespan hooks.
- `app/services/` – scraping orchestration, Firecrawl integration, URL pattern helpers.
- `app/models/` – SQLAlchemy models (`Dealer`, `Vehicle`, `DealerInventory`, etc.).
- `app/api/` – REST endpoints for dealers, vehicles, inventory, imports, and scraping triggers.
- `scripts/` – CLI utilities (single scrape, batch scrape, dealer URL updates, DB seeding).
- `alembic/` – database migration environment.

Refer to the documentation under [`docs/services`](../docs/services/) and [`docs/scripts`](../docs/scripts/) for deep dives into each service or script.
