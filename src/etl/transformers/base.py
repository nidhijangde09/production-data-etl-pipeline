"""Abstract Base Transformer interface."""

from abc import ABC, abstractmethod
from typing import Any
import pandas as pd


class BaseTransformer(ABC):
    """Abstract interface for all transformation components."""

    @abstractmethod
    def transform(self, df: pd.DataFrame, **kwargs: Any) -> pd.DataFrame:
        """Execute transformation and return a cleansed/normalized DataFrame."""
        raise NotImplementedError
