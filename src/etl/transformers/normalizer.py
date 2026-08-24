"""Data normalization for types, timestamps, and categorical business dimensions."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict
import pandas as pd
from etl.transformers.base import BaseTransformer

# Categorical mapping dictionaries for standardizing diverse legacy representations
PAYMENT_METHOD_MAPPING: Dict[str, str] = {
    "credit": "CREDIT_CARD",
    "credit_card": "CREDIT_CARD",
    "credit card": "CREDIT_CARD",
    "cc": "CREDIT_CARD",
    "visa": "CREDIT_CARD",
    "mastercard": "CREDIT_CARD",
    "amex": "CREDIT_CARD",
    "debit": "DEBIT_CARD",
    "debit_card": "DEBIT_CARD",
    "debit card": "DEBIT_CARD",
    "paypal": "PAYPAL",
    "apple_pay": "APPLE_PAY",
    "apple pay": "APPLE_PAY",
    "google_pay": "GOOGLE_PAY",
    "google pay": "GOOGLE_PAY",
    "bank_transfer": "BANK_TRANSFER",
    "bank transfer": "BANK_TRANSFER",
    "wire": "BANK_TRANSFER",
    "wire_transfer": "BANK_TRANSFER",
    "cash": "CASH",
}


class DataNormalizer(BaseTransformer):
    """Normalizes dates, numbers, IDs, and categorical enumerations."""

    def normalize_dates(self, df: pd.DataFrame, date_columns: list[str]) -> pd.DataFrame:
        """Parse various date formats into standardized UTC datetimes."""
        normalized_df = df.copy()
        for col in date_columns:
            if col in normalized_df.columns:
                normalized_df[col] = pd.to_datetime(
                    normalized_df[col],
                    format="mixed",
                    errors="coerce",
                    utc=True,
                )
        return normalized_df

    def normalize_categorical_payment(self, df: pd.DataFrame, payment_col: str = "payment_method") -> pd.DataFrame:
        """Standardize payment method values to uppercase canonical enum values."""
        normalized_df = df.copy()
        if payment_col in normalized_df.columns:
            normalized_df[payment_col] = normalized_df[payment_col].apply(
                lambda val: PAYMENT_METHOD_MAPPING.get(str(val).strip().lower(), str(val).upper().replace(" ", "_"))
                if pd.notna(val)
                else val
            )
        return normalized_df

    def normalize_numerics(
        self,
        df: pd.DataFrame,
        integer_cols: list[str] | None = None,
        decimal_cols: list[str] | None = None,
    ) -> pd.DataFrame:
        """Convert numbers to standardized int and Decimal / Float values."""
        normalized_df = df.copy()
        if integer_cols:
            for col in integer_cols:
                if col in normalized_df.columns:
                    normalized_df[col] = pd.to_numeric(normalized_df[col], errors="coerce")

        if decimal_cols:
            for col in decimal_cols:
                if col in normalized_df.columns:
                    normalized_df[col] = pd.to_numeric(normalized_df[col], errors="coerce").round(2)

        return normalized_df

    def transform(self, df: pd.DataFrame, **kwargs: Any) -> pd.DataFrame:
        """Apply comprehensive normalization suite."""
        if df.empty:
            return df.copy()

        df_norm = self.normalize_dates(df, ["sale_date", "ordered_at", "created_at", "registration_date"])
        df_norm = self.normalize_categorical_payment(df_norm, "payment_method")
        df_norm = self.normalize_categorical_payment(df_norm, "payment_type")
        df_norm = self.normalize_numerics(
            df_norm,
            integer_cols=["quantity", "order_qty", "qty"],
            decimal_cols=["unit_price", "price_each", "price", "total_amount"],
        )
        return df_norm
