"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Pipeline runtime configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Data Warehouse Connection
    DATABASE_URL: str = Field(
        default="postgresql+psycopg://postgres@localhost:5433/production_dw",
        description="Target PostgreSQL connection string",
    )
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5433
    POSTGRES_DB: str = "production_dw"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: Optional[str] = ""

    # Source C: Legacy Database Connection
    SOURCE_DB_URL: str = Field(
        default="postgresql+psycopg://postgres@localhost:5433/legacy_source_db",
        description="Source relational database connection string",
    )

    # Source B: REST API Settings
    API_BASE_URL: str = "http://127.0.0.1:8008/api/v1"
    API_TIMEOUT_SECONDS: int = 10
    API_MAX_RETRIES: int = 3
    API_PAGE_SIZE: int = 50

    # Source A: CSV Settings
    CSV_SOURCE_DIR: str = "./data/raw"
    CSV_FILE_PATTERN: str = "sales_*.csv"

    # Pipeline Execution Settings
    PIPELINE_BATCH_SIZE: int = 500
    PIPELINE_ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"  # "json" or "text"

    # Storage Paths
    WATERMARK_STORAGE_DIR: str = "./data/metadata"
    QUARANTINE_STORAGE_DIR: str = "./data/quarantine"

    @property
    def watermark_path(self) -> Path:
        """Return directory path for watermarks."""
        path = Path(self.WATERMARK_STORAGE_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def quarantine_path(self) -> Path:
        """Return directory path for file-based quarantine records."""
        path = Path(self.QUARANTINE_STORAGE_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache()
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()
