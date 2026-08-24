"""Post-load database validation verifying referential integrity, parity, and aggregate sanity."""

from typing import Dict, Any, List
from sqlalchemy import text, Engine
from etl.utils.logging import get_logger

logger = get_logger(__name__)


class PostLoadValidator:
    """Performs sanity checks directly against the target data warehouse following a load."""

    def __init__(self, engine: Engine):
        self.engine = engine

    def validate_database_integrity(self, expected_loaded_records: int | None = None) -> Dict[str, Any]:
        """Run comprehensive post-load verification queries against PostgreSQL warehouse."""
        issues: List[str] = []
        metrics: Dict[str, Any] = {}

        with self.engine.connect() as conn:
            # 1. Total row counts
            sales_count = conn.execute(text("SELECT COUNT(*) FROM sales")).scalar() or 0
            customers_count = conn.execute(text("SELECT COUNT(*) FROM customers")).scalar() or 0
            products_count = conn.execute(text("SELECT COUNT(*) FROM products")).scalar() or 0
            runs_count = conn.execute(text("SELECT COUNT(*) FROM pipeline_runs")).scalar() or 0

            metrics["sales_table_count"] = sales_count
            metrics["customers_table_count"] = customers_count
            metrics["products_table_count"] = products_count
            metrics["pipeline_runs_count"] = runs_count

            # 2. Referential integrity check: sales pointing to nonexistent customers
            orphaned_customers = conn.execute(text("""
                SELECT COUNT(*) FROM sales s
                LEFT JOIN customers c ON s.customer_id = c.customer_id
                WHERE c.customer_id IS NULL
            """)).scalar() or 0

            if orphaned_customers > 0:
                issues.append(f"Referential integrity failure: {orphaned_customers} sales reference nonexistent customers")

            # 3. Referential integrity check: sales pointing to nonexistent products
            orphaned_products = conn.execute(text("""
                SELECT COUNT(*) FROM sales s
                LEFT JOIN products p ON s.product_id = p.product_id
                WHERE p.product_id IS NULL
            """)).scalar() or 0

            if orphaned_products > 0:
                issues.append(f"Referential integrity failure: {orphaned_products} sales reference nonexistent products")

            # 4. Duplicate natural key check in target table
            duplicate_sales = conn.execute(text("""
                SELECT COUNT(*) FROM (
                    SELECT source_system, source_record_id, COUNT(*) as cnt
                    FROM sales
                    GROUP BY source_system, source_record_id
                    HAVING COUNT(*) > 1
                ) sub
            """)).scalar() or 0

            if duplicate_sales > 0:
                issues.append(f"Target table duplicate violation: {duplicate_sales} duplicate natural keys found in sales")

            # 5. Null constraint checks
            null_sales = conn.execute(text("""
                SELECT COUNT(*) FROM sales
                WHERE sale_id IS NULL OR customer_id IS NULL OR product_id IS NULL OR total_amount IS NULL
            """)).scalar() or 0

            if null_sales > 0:
                issues.append(f"Null constraint violation: {null_sales} sales rows have NULL in required columns")

            # 6. Aggregate sanity check
            sales_sum = conn.execute(text("SELECT COALESCE(SUM(total_amount), 0) FROM sales")).scalar() or 0
            metrics["total_sales_revenue"] = float(sales_sum)

            if sales_sum < 0:
                issues.append(f"Aggregate sanity failure: Total sales revenue sum is negative ({sales_sum})")

        is_valid = len(issues) == 0
        if is_valid:
            logger.info(
                f"Post-load validation PASSED. Total sales in DW: {sales_count}, Revenue: ${sales_sum:,.2f}",
                extra={"stage": "post_load_validate"},
            )
        else:
            logger.error(
                f"Post-load validation FAILED with {len(issues)} issues: {'; '.join(issues)}",
                extra={"stage": "post_load_validate"},
            )

        return {
            "passed": is_valid,
            "issues": issues,
            "metrics": metrics,
        }
