"""Unit tests for individual data quality rules and DataQualityEngine."""

import pandas as pd
import pytest
from etl.validators.rules import (
    NullValueCheck,
    DuplicateCheck,
    NumericRangeCheck,
    ValidDateCheck,
    CategoricalMembershipCheck,
)
from etl.validators.quality_engine import DataQualityEngine


class TestDataQualityRules:
    """Unit tests for individual rule evaluation."""

    def test_null_value_check(self):
        df = pd.DataFrame({"cust_id": ["C1", None, "C3"], "prod_id": ["P1", "P2", ""]})
        rule = NullValueCheck(columns=["cust_id", "prod_id"])
        result = rule.evaluate(df, source="TEST")

        assert result.status == "FAIL"
        assert result.records_failed == 2  # row 1 (null cust), row 2 (empty prod)
        assert 1 in result.failed_indices
        assert 2 in result.failed_indices

    def test_duplicate_check(self):
        df = pd.DataFrame({"source_system": ["CSV", "CSV", "CSV"], "source_id": ["101", "102", "101"]})
        rule = DuplicateCheck(subset=["source_system", "source_id"])
        result = rule.evaluate(df, source="TEST")

        assert result.status == "FAIL"
        assert result.records_failed == 1
        assert 2 in result.failed_indices

    def test_numeric_range_check(self):
        df = pd.DataFrame({"quantity": [1, 0, -5, 10]})
        rule = NumericRangeCheck(column="quantity", min_value=0, inclusive_min=False)
        result = rule.evaluate(df, source="TEST")

        assert result.status == "FAIL"
        assert result.records_failed == 2  # 0 and -5 fail (strict > 0)
        assert set(result.failed_indices) == {1, 2}

    def test_valid_date_check(self):
        df = pd.DataFrame({"sale_date": ["2026-01-10 12:00:00", "2099-12-31 00:00:00", "invalid_dt"]})
        rule = ValidDateCheck(column="sale_date", max_future_days=1)
        result = rule.evaluate(df, source="TEST")

        assert result.status == "FAIL"
        assert result.records_failed == 2  # 2099 and invalid_dt
        assert set(result.failed_indices) == {1, 2}

    def test_categorical_membership_check(self):
        df = pd.DataFrame({"payment_method": ["CREDIT_CARD", "PAYPAL", "DOGECOIN"]})
        rule = CategoricalMembershipCheck(column="payment_method", allowed_values={"CREDIT_CARD", "PAYPAL", "CASH"})
        result = rule.evaluate(df, source="TEST")

        assert result.status == "FAIL"
        assert result.records_failed == 1
        assert 2 in result.failed_indices


class TestDataQualityEngine:
    """Tests for DataQualityEngine record partitioning and error aggregation."""

    def test_quality_engine_partitions_valid_and_rejected(self, sample_invalid_df: pd.DataFrame):
        engine = DataQualityEngine()
        df_valid, df_rejected, summaries = engine.validate(sample_invalid_df, source_name="TEST_SRC")

        assert df_valid.empty  # all 4 rows in sample_invalid_df had intentional violations
        assert len(df_rejected) == 4
        assert "rejection_reasons" in df_rejected.columns
        # Each rejected row must have at least one rejection reason
        for reasons in df_rejected["rejection_reasons"]:
            assert len(reasons) >= 1

    def test_quality_engine_passes_clean_data(self):
        clean_df = pd.DataFrame([{
            "source_system": "CSV",
            "source_record_id": "CLEAN-01",
            "customer_id": "CUST-01",
            "product_id": "PROD-01",
            "quantity": 2,
            "unit_price": 50.0,
            "total_amount": 100.0,
            "sale_date": "2026-01-10 10:00:00",
            "payment_method": "CREDIT_CARD",
        }])

        engine = DataQualityEngine()
        df_valid, df_rejected, summaries = engine.validate(clean_df, source_name="CLEAN_TEST")

        assert len(df_valid) == 1
        assert df_rejected.empty
        assert all(s.status == "PASS" for s in summaries)
