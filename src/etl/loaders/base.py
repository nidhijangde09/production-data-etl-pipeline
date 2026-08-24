"""Base loader interface and load result summary container."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any
import pandas as pd


@dataclass
class LoadResult:
    """Standard outcome wrapper for database load operations."""

    records_received: int
    records_inserted: int
    records_updated: int
    records_rejected: int
    is_successful: bool
    error_message: str | None = None


class BaseLoader(ABC):
    """Abstract base class for target data warehouse loaders."""

    @abstractmethod
    def load_sales(self, df_valid: pd.DataFrame, batch_size: int = 500) -> LoadResult:
        """Load valid records into target warehouse tables."""
        raise NotImplementedError
