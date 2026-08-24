"""Loaders for target database ingestion and quarantine storage."""

from etl.loaders.base import BaseLoader, LoadResult
from etl.loaders.postgres_loader import PostgresLoader

__all__ = ["BaseLoader", "LoadResult", "PostgresLoader"]
