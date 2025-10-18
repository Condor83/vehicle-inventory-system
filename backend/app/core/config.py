"""Application configuration settings."""
from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    DATABASE_URL: str = Field(..., description="PostgreSQL connection URL")
    DATABASE_ECHO: bool = Field(False, description="Echo SQL queries")

    # Redis
    REDIS_URL: str = Field("redis://localhost:6379/0", description="Redis connection URL")

    # API
    API_PREFIX: str = Field("/api", description="API route prefix")
    API_VERSION: str = Field("v1", description="API version")
    DEBUG: bool = Field(False, description="Debug mode")
    SECRET_KEY: str = Field(..., description="Secret key for JWT")

    # CORS
    CORS_ORIGINS: List[str] = Field(
        ["http://localhost:3000", "http://localhost:8000"],
        description="Allowed CORS origins"
    )

    # Celery
    CELERY_BROKER_URL: str = Field("redis://localhost:6379/0", description="Celery broker URL")
    CELERY_RESULT_BACKEND: str = Field("redis://localhost:6379/0", description="Celery result backend")

    # Firecrawl
    FIRECRAWL_API_KEY: Optional[str] = Field(None, description="Firecrawl API key")
    FIRECRAWL_API_URL: str = Field("https://api.firecrawl.dev", description="Firecrawl API URL")

    # Scraping
    SCRAPING_USER_AGENT: str = Field(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        description="User agent for web scraping"
    )
    SCRAPING_TIMEOUT: int = Field(30, description="Scraping timeout in seconds")
    SCRAPING_MAX_RETRIES: int = Field(3, description="Maximum scraping retries")

    # Logging
    LOG_LEVEL: str = Field("INFO", description="Logging level")
    LOG_FILE: str = Field("logs/app.log", description="Log file path")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


# Create settings instance
settings = Settings()