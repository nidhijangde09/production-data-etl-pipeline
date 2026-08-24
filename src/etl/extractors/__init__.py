"""Extractors for multi-source data ingestion."""

from etl.extractors.base import BaseExtractor, ExtractionResult
from etl.extractors.csv_extractor import CSVExtractor
from etl.extractors.api_extractor import RestApiExtractor
from etl.extractors.db_extractor import RelationalDbExtractor

__all__ = [
    "BaseExtractor",
    "ExtractionResult",
    "CSVExtractor",
    "RestApiExtractor",
    "RelationalDbExtractor",
]
