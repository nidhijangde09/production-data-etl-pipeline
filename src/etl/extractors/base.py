"""Abstract Base Extractor and Extraction Result containers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional
import pandas as pd


@dataclass
class ExtractionResult:
    """Standardized output wrapper for extractor executions."""

    source_system: str
    dataframe: pd.DataFrame
    records_extracted: int
    extracted_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = field(default_factory=dict)
    watermark_value: Optional[str] = None
    is_successful: bool = True
    error_message: Optional[str] = None


class BaseExtractor(ABC):
    """Abstract base class for all data extractors."""

    def __init__(self, source_name: str):
        self.source_name = source_name

    @abstractmethod
    def extract(self, **kwargs: Any) -> ExtractionResult:
        """Execute extraction and return an ExtractionResult containing a DataFrame."""
        raise NotImplementedError
