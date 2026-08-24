"""Data cleaning utilities for whitespace trimming, null standardization, and string sanitization."""

from typing import Any, List
import numpy as np
import pandas as pd
from etl.transformers.base import BaseTransformer

NULL_EQUIVALENTS: List[str] = [
    "",
    "none",
    "null",
    "nan",
    "n/a",
    "na",
    "nil",
    "undefined",
    "?",
    "-",
]


class DataCleaner(BaseTransformer):
    """Performs foundational data cleaning on tabular data."""

    def __init__(self, custom_nulls: List[str] | None = None):
        self.null_values = set(NULL_EQUIVALENTS + (custom_nulls or []))

    def trim_whitespace(self, df: pd.DataFrame) -> pd.DataFrame:
        """Strip leading/trailing whitespace from all object/string columns."""
        cleaned_df = df.copy()
        for col in cleaned_df.select_dtypes(include=["object"]).columns:
            cleaned_df[col] = cleaned_df[col].apply(
                lambda val: val.strip() if isinstance(val, str) else val
            )
        return cleaned_df

    def standardize_nulls(self, df: pd.DataFrame) -> pd.DataFrame:
        """Convert various string representations of missing values to standard NaN / None."""
        cleaned_df = df.copy()
        for col in cleaned_df.columns:
            cleaned_df[col] = cleaned_df[col].apply(
                lambda val: np.nan if isinstance(val, str) and val.strip().lower() in self.null_values else val
            )
        return cleaned_df

    def transform(self, df: pd.DataFrame, **kwargs: Any) -> pd.DataFrame:
        """Clean whitespace and standardize missing values across all columns."""
        if df.empty:
            return df.copy()

        df_cleaned = self.trim_whitespace(df)
        df_cleaned = self.standardize_nulls(df_cleaned)
        return df_cleaned
