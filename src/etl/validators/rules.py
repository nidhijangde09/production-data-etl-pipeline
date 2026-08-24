"""Concrete Data Quality Rules enforcing schema constraints and business invariants."""

from datetime import datetime, timezone, timedelta
from typing import List, Set, Optional
import pandas as pd
from etl.validators.base import BaseQualityCheck, ValidationResult


class NullValueCheck(BaseQualityCheck):
    """Verifies that mandatory columns do not contain null/NaN values."""

    def __init__(self, columns: List[str], severity: str = "ERROR"):
        super().__init__(name=f"not_null_check_{'_'.join(columns)}", severity=severity)
        self.columns = columns

    def evaluate(self, df: pd.DataFrame, source: str = "UNKNOWN") -> ValidationResult:
        total_rows = len(df)
        if total_rows == 0:
            return ValidationResult(
                check_name=self.name,
                source=source,
                status="PASS",
                severity=self.severity,
                records_checked=0,
                records_failed=0,
            )

        failed_indices: Set[int] = set()
        missing_cols = [c for c in self.columns if c not in df.columns]
        if missing_cols:
            # If mandatory column is entirely missing, all rows fail
            failed_indices = set(df.index)
            return ValidationResult(
                check_name=self.name,
                source=source,
                status="FAIL",
                severity="CRITICAL",
                records_checked=total_rows,
                records_failed=total_rows,
                failed_indices=failed_indices,
                failure_reason=f"Mandatory columns missing from dataframe: {missing_cols}",
            )

        for col in self.columns:
            null_mask = df[col].isna() | (df[col] == "")
            null_idx = set(df[null_mask].index)
            failed_indices.update(null_idx)

        failed_count = len(failed_indices)
        status = "FAIL" if failed_count > 0 else "PASS"
        reason = f"{failed_count} records have NULL values in required fields: {self.columns}" if failed_count > 0 else ""

        return ValidationResult(
            check_name=self.name,
            source=source,
            status=status,
            severity=self.severity,
            records_checked=total_rows,
            records_failed=failed_count,
            failed_indices=failed_indices,
            failure_reason=reason,
        )


class DuplicateCheck(BaseQualityCheck):
    """Identifies duplicate records based on primary natural key or composite business keys."""

    def __init__(self, subset: List[str], severity: str = "ERROR"):
        super().__init__(name=f"duplicate_check_{'_'.join(subset)}", severity=severity)
        self.subset = subset

    def evaluate(self, df: pd.DataFrame, source: str = "UNKNOWN") -> ValidationResult:
        total_rows = len(df)
        if total_rows == 0:
            return ValidationResult(
                check_name=self.name,
                source=source,
                status="PASS",
                severity=self.severity,
                records_checked=0,
                records_failed=0,
            )

        valid_subset = [c for c in self.subset if c in df.columns]
        if not valid_subset:
            return ValidationResult(
                check_name=self.name,
                source=source,
                status="PASS",
                severity=self.severity,
                records_checked=total_rows,
                records_failed=0,
            )

        # Mark duplicates (keep='first' so only subsequent duplicate instances fail)
        dup_mask = df.duplicated(subset=valid_subset, keep="first")
        failed_indices = set(df[dup_mask].index)
        failed_count = len(failed_indices)

        status = "FAIL" if failed_count > 0 else "PASS"
        reason = f"{failed_count} duplicate records detected on keys {valid_subset}" if failed_count > 0 else ""

        return ValidationResult(
            check_name=self.name,
            source=source,
            status=status,
            severity=self.severity,
            records_checked=total_rows,
            records_failed=failed_count,
            failed_indices=failed_indices,
            failure_reason=reason,
        )


class NumericRangeCheck(BaseQualityCheck):
    """Enforces mathematical boundaries (e.g. quantity > 0, unit_price >= 0)."""

    def __init__(
        self,
        column: str,
        min_value: Optional[float] = None,
        max_value: Optional[float] = None,
        inclusive_min: bool = True,
        inclusive_max: bool = True,
        severity: str = "ERROR",
    ):
        super().__init__(name=f"numeric_range_{column}", severity=severity)
        self.column = column
        self.min_value = min_value
        self.max_value = max_value
        self.inclusive_min = inclusive_min
        self.inclusive_max = inclusive_max

    def evaluate(self, df: pd.DataFrame, source: str = "UNKNOWN") -> ValidationResult:
        total_rows = len(df)
        if total_rows == 0 or self.column not in df.columns:
            return ValidationResult(
                check_name=self.name,
                source=source,
                status="PASS",
                severity=self.severity,
                records_checked=total_rows,
                records_failed=0,
            )

        numeric_series = pd.to_numeric(df[self.column], errors="coerce")
        # Records that failed conversion (NaN) or violate bounds
        invalid_mask = numeric_series.isna()

        if self.min_value is not None:
            if self.inclusive_min:
                invalid_mask |= numeric_series < self.min_value
            else:
                invalid_mask |= numeric_series <= self.min_value

        if self.max_value is not None:
            if self.inclusive_max:
                invalid_mask |= numeric_series > self.max_value
            else:
                invalid_mask |= numeric_series >= self.max_value

        failed_indices = set(df[invalid_mask].index)
        failed_count = len(failed_indices)

        status = "FAIL" if failed_count > 0 else "PASS"
        reason = (
            f"{failed_count} records violate range condition for '{self.column}' (min: {self.min_value}, max: {self.max_value})"
            if failed_count > 0
            else ""
        )

        return ValidationResult(
            check_name=self.name,
            source=source,
            status=status,
            severity=self.severity,
            records_checked=total_rows,
            records_failed=failed_count,
            failed_indices=failed_indices,
            failure_reason=reason,
        )


class ValidDateCheck(BaseQualityCheck):
    """Validates date format and asserts date is not in future (> 1 day buffer) or too ancient (< 2000)."""

    def __init__(self, column: str, max_future_days: int = 1, severity: str = "ERROR"):
        super().__init__(name=f"valid_date_{column}", severity=severity)
        self.column = column
        self.max_future_days = max_future_days

    def evaluate(self, df: pd.DataFrame, source: str = "UNKNOWN") -> ValidationResult:
        total_rows = len(df)
        if total_rows == 0 or self.column not in df.columns:
            return ValidationResult(
                check_name=self.name,
                source=source,
                status="PASS",
                severity=self.severity,
                records_checked=total_rows,
                records_failed=0,
            )

        date_series = pd.to_datetime(df[self.column], errors="coerce", utc=True)
        now = datetime.now(timezone.utc)
        max_allowed_date = now + timedelta(days=self.max_future_days)
        min_allowed_date = datetime(2000, 1, 1, tzinfo=timezone.utc)

        invalid_mask = date_series.isna() | (date_series > max_allowed_date) | (date_series < min_allowed_date)
        failed_indices = set(df[invalid_mask].index)
        failed_count = len(failed_indices)

        status = "FAIL" if failed_count > 0 else "PASS"
        reason = (
            f"{failed_count} records contain unparseable or unrealistic dates in '{self.column}'"
            if failed_count > 0
            else ""
        )

        return ValidationResult(
            check_name=self.name,
            source=source,
            status=status,
            severity=self.severity,
            records_checked=total_rows,
            records_failed=failed_count,
            failed_indices=failed_indices,
            failure_reason=reason,
        )


class CategoricalMembershipCheck(BaseQualityCheck):
    """Asserts that a column's values belong to an authorized enumeration set."""

    def __init__(self, column: str, allowed_values: Set[str], severity: str = "ERROR"):
        super().__init__(name=f"allowed_values_{column}", severity=severity)
        self.column = column
        self.allowed_values = allowed_values

    def evaluate(self, df: pd.DataFrame, source: str = "UNKNOWN") -> ValidationResult:
        total_rows = len(df)
        if total_rows == 0 or self.column not in df.columns:
            return ValidationResult(
                check_name=self.name,
                source=source,
                status="PASS",
                severity=self.severity,
                records_checked=total_rows,
                records_failed=0,
            )

        str_series = df[self.column].astype(str).str.strip().str.upper()
        invalid_mask = df[self.column].isna() | (~str_series.isin(self.allowed_values))
        failed_indices = set(df[invalid_mask].index)
        failed_count = len(failed_indices)

        status = "FAIL" if failed_count > 0 else "PASS"
        reason = (
            f"{failed_count} records have invalid categorical value in '{self.column}'. Allowed: {sorted(self.allowed_values)}"
            if failed_count > 0
            else ""
        )

        return ValidationResult(
            check_name=self.name,
            source=source,
            status=status,
            severity=self.severity,
            records_checked=total_rows,
            records_failed=failed_count,
            failed_indices=failed_indices,
            failure_reason=reason,
        )
