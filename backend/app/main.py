"""Main FastAPI application."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from app.core.config import settings
from app.api import dealers, vehicles, inventory, imports, scraping

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting Vehicle Inventory System API...")
    yield
    # Shutdown
    logger.info("Shutting down Vehicle Inventory System API...")


# Create FastAPI app
app = FastAPI(
    title="Vehicle Inventory & Pricing System",
    description="API for managing vehicle inventory and pricing across dealership networks",
    version=settings.API_VERSION,
    lifespan=lifespan,
    docs_url=f"{settings.API_PREFIX}/docs",
    redoc_url=f"{settings.API_PREFIX}/redoc",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(
    dealers.router,
    prefix=f"{settings.API_PREFIX}/{settings.API_VERSION}/dealers",
    tags=["dealers"]
)
app.include_router(
    vehicles.router,
    prefix=f"{settings.API_PREFIX}/{settings.API_VERSION}/vehicles",
    tags=["vehicles"]
)
app.include_router(
    inventory.router,
    prefix=f"{settings.API_PREFIX}/{settings.API_VERSION}/inventory",
    tags=["inventory"]
)
app.include_router(
    imports.router,
    prefix=f"{settings.API_PREFIX}/{settings.API_VERSION}/import",
    tags=["import"]
)
app.include_router(
    scraping.router,
    prefix=f"{settings.API_PREFIX}/{settings.API_VERSION}/scraping",
    tags=["scraping"]
)


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "Vehicle Inventory & Pricing System API",
        "version": settings.API_VERSION,
        "docs": f"{settings.API_PREFIX}/docs"
    }


@app.get(f"{settings.API_PREFIX}/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "version": settings.API_VERSION
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG
    )