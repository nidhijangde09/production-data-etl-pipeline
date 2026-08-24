"""Unit tests for cleaning, normalization, and domain transformations."""

import numpy as np
import pandas as pd
import pytest
from etl.transformers.cleaner import DataCleaner
from etl.transformers.normalizer import DataNormalizer
from etl.transformers.sales_transformer import UnifiedSalesTransformer


class TestDataCleaner:
    """Tests for string trimming and null token standardization."""

    def test_trim_whitespace(self):
        df = pd.DataFrame({"col_a": ["  abc  ", "xyz   ", "  123"]})
        cleaner = DataCleaner()
        result = cleaner.trim_whitespace(df)
        assert result["col_a"].tolist() == ["abc", "xyz", "123"]

    def test_standardize_null_tokens(self):
        df = pd.DataFrame({"col_a": ["valid", "NULL", "N/A", "none", "", "nan", "ok"]})
        cleaner = DataCleaner()
        result = cleaner.standardize_nulls(df)
        assert result["col_a"].iloc[0] == "valid"
        assert pd.isna(result["col_a"].iloc[1])
        assert pd.isna(result["col_a"].iloc[2])
        assert pd.isna(result["col_a"].iloc[3])
        assert pd.isna(result["col_a"].iloc[4])
        assert pd.isna(result["col_a"].iloc[5])
        assert result["col_a"].iloc[6] == "ok"


class TestDataNormalizer:
    """Tests for datetime, categorical, and numeric normalization."""

    def test_normalize_dates(self):
        df = pd.DataFrame({"sale_date": ["2026-01-10 14:00:00", "2026/02/15", "invalid_date"]})
        normalizer = DataNormalizer()
        result = normalizer.normalize_dates(df, ["sale_date"])

        assert pd.notna(result["sale_date"].iloc[0])
        assert pd.notna(result["sale_date"].iloc[1])
        assert pd.isna(result["sale_date"].iloc[2])

    def test_normalize_payment_methods(self):
        df = pd.DataFrame({"payment_method": ["credit card", "cc", "Debit", "paypal", "wire_transfer", "cash"]})
        normalizer = DataNormalizer()
        result = normalizer.normalize_categorical_payment(df)

        expected = ["CREDIT_CARD", "CREDIT_CARD", "DEBIT_CARD", "PAYPAL", "BANK_TRANSFER", "CASH"]
        assert result["payment_method"].tolist() == expected

    def test_normalize_numerics(self):
        df = pd.DataFrame({"quantity": ["2", "invalid", "10"], "unit_price": ["19.999", "50", "abc"]})
        normalizer = DataNormalizer()
        result = normalizer.normalize_numerics(df, integer_cols=["quantity"], decimal_cols=["unit_price"])

        assert result["quantity"].iloc[0] == 2
        assert pd.isna(result["quantity"].iloc[1])
        assert result["quantity"].iloc[2] == 10
        assert result["unit_price"].iloc[0] == 20.00
        assert result["unit_price"].iloc[1] == 50.00
        assert pd.isna(result["unit_price"].iloc[2])


class TestUnifiedSalesTransformer:
    """Tests for cross-source schema harmonizing and calculation."""

    def test_transform_csv_source(self, sample_raw_csv_df: pd.DataFrame):
        transformer = UnifiedSalesTransformer()
        transformed = transformer.transform(sample_raw_csv_df, source_system="CSV")

        assert len(transformed) == 2
        assert "total_amount" in transformed.columns
        assert transformed["total_amount"].iloc[0] == 201.00  # 2 * 100.50
        assert transformed["total_amount"].iloc[1] == 50.00   # 1 * 50.00
        assert transformed["customer_id"].iloc[0] == "CUST-01"
        assert pd.isna(transformed["customer_email"].iloc[1])  # 'NULL' was cleaned to NaN
        assert transformed["source_system"].iloc[0] == "CSV"

    def test_transform_rest_api_source(self):
        api_df = pd.DataFrame([{
            "transaction_id": "TXN-99",
            "crm_cust_id": "C-99",
            "full_name": "Dave",
            "sku": "SKU-1",
            "qty": 3,
            "unit_cost": 10.0,
            "transaction_timestamp": "2026-01-20T10:00:00Z",
            "payment": "cc",
        }])

        transformer = UnifiedSalesTransformer()
        transformed = transformer.transform(api_df, source_system="REST_API")

        assert transformed["customer_id"].iloc[0] == "C-99"
        assert transformed["product_id"].iloc[0] == "SKU-1"
        assert transformed["quantity"].iloc[0] == 3
        assert transformed["unit_price"].iloc[0] == 10.0
        assert transformed["total_amount"].iloc[0] == 30.0
        assert transformed["payment_method"].iloc[0] == "CREDIT_CARD"
        assert transformed["source_record_id"].iloc[0] == "TXN-99"
