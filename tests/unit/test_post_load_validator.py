"""Unit tests for PostLoadValidator covering integrity anomalies."""

import pytest
from sqlalchemy import create_engine, text, Engine
from etl.config.database import Base
from etl.validators.post_load_validator import PostLoadValidator


class TestPostLoadValidator:
    """Tests post-load integrity checks against database state."""

    def test_post_load_passes_on_consistent_db(self, in_memory_engine: Engine):
        with in_memory_engine.begin() as conn:
            conn.execute(text("INSERT INTO customers (customer_id, customer_name) VALUES ('C1', 'Customer 1')"))
            conn.execute(text("INSERT INTO products (product_id, product_name) VALUES ('P1', 'Product 1')"))
            conn.execute(text("""
                INSERT INTO sales (sale_id, customer_id, product_id, quantity, unit_price, total_amount, sale_date, payment_method, source_system, source_record_id)
                VALUES ('S1', 'C1', 'P1', 1, 10.0, 10.0, '2026-01-10', 'CREDIT_CARD', 'CSV', 'REC-1')
            """))

        validator = PostLoadValidator(engine=in_memory_engine)
        report = validator.validate_database_integrity()

        assert report["passed"] is True
        assert len(report["issues"]) == 0
        assert report["metrics"]["sales_table_count"] == 1
        assert report["metrics"]["total_sales_revenue"] == 10.0

    def test_post_load_detects_orphaned_references(self, in_memory_engine: Engine):
        # Insert a sale referencing non-existent customer and product directly without FK constraints in SQLite
        with in_memory_engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO sales (sale_id, customer_id, product_id, quantity, unit_price, total_amount, sale_date, payment_method, source_system, source_record_id)
                VALUES ('S-ORPHAN', 'C_NONEXIST', 'P_NONEXIST', 1, 50.0, 50.0, '2026-01-10', 'CREDIT_CARD', 'CSV', 'REC-ORPHAN')
            """))

        validator = PostLoadValidator(engine=in_memory_engine)
        report = validator.validate_database_integrity()

        assert report["passed"] is False
        assert any("nonexistent customers" in issue for issue in report["issues"])
        assert any("nonexistent products" in issue for issue in report["issues"])
