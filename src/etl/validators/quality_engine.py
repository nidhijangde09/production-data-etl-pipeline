"""Data Quality Engine executing rule suites and quarantining invalid records."""

from typing import Dict, List, Set, Tuple
import pandas as pd
from etl.models.contracts import QualityCheckResult
from etl.utils.logging import get_logger
from etl.validators.base import BaseQualityCheck, ValidationResult
from etl.validators.rules import (
    NullValueCheck,
    DuplicateCheck,
    NumericRangeCheck,
    ValidDateCheck,
    CategoricalMembershipCheck,
)

logger = get_logger(__name__)

ALLOWED_PAYMENT_METHODS: Set[str] = {
    "CREDIT_CARD",
    "DEBIT_CARD",
    "PAYPAL",
    "APPLE_PAY",
    "GOOGLE_PAY",
    "BANK_TRANSFER",
    "CASH",
}


def get_default_sales_rules() -> List[BaseQualityCheck]:
    """Return comprehensive standard rule suite for sales records."""
    return [
        # Missing values
        NullValueCheck(
            columns=["customer_id", "product_id", "quantity", "unit_price", "sale_date"],
            severity="ERROR",
        ),
        # Duplicates on natural source key
        DuplicateCheck(
            subset=["source_system", "source_record_id"],
            severity="ERROR",
        ),
        # Mathematical business invariants
        NumericRangeCheck(column="quantity", min_value=0, inclusive_min=False, severity="ERROR"),  # quantity > 0
        NumericRangeCheck(column="unit_price", min_value=0, inclusive_min=True, severity="ERROR"),  # unit_price >= 0
        NumericRangeCheck(column="total_amount", min_value=0, inclusive_min=True, severity="ERROR"),  # total >= 0
        # Valid date bounds
        ValidDateCheck(column="sale_date", max_future_days=1, severity="ERROR"),
        # Categorical domain check
        CategoricalMembershipCheck(
            column="payment_method",
            allowed_values=ALLOWED_PAYMENT_METHODS,
            severity="ERROR",
        ),
    ]


class DataQualityEngine:
    """Orchestrates validation rules, segments valid vs rejected records, and generates reports."""

    def __init__(self, rules: List[BaseQualityCheck] | None = None):
        self.rules = rules or get_default_sales_rules()

    def validate(
        self,
        df: pd.DataFrame,
        source_name: str = "UNKNOWN",
    ) -> Tuple[pd.DataFrame, pd.DataFrame, List[QualityCheckResult]]:
        """Evaluate all rules, partition DataFrame into valid and quarantined subsets, and return audit summary."""
        if df.empty:
            return pd.DataFrame(), pd.DataFrame(), []

        row_reasons: Dict[int, List[str]] = {idx: [] for idx in df.index}
        all_failed_indices: Set[int] = set()
        check_summaries: List[QualityCheckResult] = []

        logger.info(
            f"Starting Data Quality validation for '{source_name}' ({len(df)} records, {len(self.rules)} rules)",
            extra={"stage": "validate", "source": source_name, "records_processed": len(df)},
        )

        for rule in self.rules:
            result: ValidationResult = rule.evaluate(df, source=source_name)

            check_summaries.append(
                QualityCheckResult(
                    check_name=result.check_name,
                    source=result.source,
                    status=result.status,
                    severity=result.severity,
                    records_checked=result.records_checked,
                    records_failed=result.records_failed,
                    failure_rate=result.failure_rate,
                    failure_reason=result.failure_reason or None,
                )
            )

            if result.status == "FAIL":
                all_failed_indices.update(result.failed_indices)
                for idx in result.failed_indices:
                    row_reasons[idx].append(f"[{rule.name}]: {result.failure_reason}")
                logger.warning(
                    f"DQ Rule '{rule.name}' failed on {result.records_failed}/{result.records_checked} rows (rate: {result.failure_rate:.1%})",
                    extra={"stage": "validate", "source": source_name},
                )
            else:
                logger.debug(f"DQ Rule '{rule.name}' passed successfully.", extra={"stage": "validate", "source": source_name})

        # Partition dataframe
        valid_mask = ~df.index.isin(all_failed_indices)
        df_valid = df[valid_mask].copy()

        df_rejected = df[df.index.isin(all_failed_indices)].copy()
        if not df_rejected.empty:
            df_rejected["rejection_reasons"] = df_rejected.index.map(lambda idx: row_reasons.get(idx, []))

        logger.info(
            f"DQ Summary for '{source_name}': {len(df_valid)} valid rows, {len(df_rejected)} quarantined rows",
            extra={
                "stage": "validate",
                "source": source_name,
                "records_valid": len(df_valid),
                "records_rejected": len(df_rejected),
            },
        )

        return df_valid, df_rejected, check_summaries
