"""Unit tests for PostgresLoader and database batch upsert mechanisms."""

from datetime import datetime, timezone
import pandas as pd
import pytest
from sqlalchemy import create_engine, text, Engine
from etl.config.database import Base
from etl.loaders.postgres_loader import PostgresLoader


class TestPostgresLoader:
    """Unit tests for loader upsert and quarantine functionality."""

    def test_load_sales_and_dimensions(self, in_memory_engine: Engine):
        loader = PostgresLoader(engine=in_memory_engine)

        sales_df = pd.DataFrame([{
            "sale_id": "SALE-001",
            "customer_id": "CUST-10",
            "customer_name": "Sarah Connor",
            "customer_email": "sarah@example.com",
            "product_id": "PROD-20",
            "product_name": "Laser Sight",
            "category": "Optics",
            "quantity": 1,
            "unit_price": 199.99,
            "total_amount": 199.99,
            "sale_date": datetime(2026, 1, 10, 10, 0, 0, tzinfo=timezone.utc),
            "payment_method": "CREDIT_CARD",
            "source_system": "CSV",
            "source_record_id": "REC-01",
        }])

        result = loader.load_sales(sales_df)
        assert result.is_successful is True
        assert result.records_inserted == 1

        with in_memory_engine.connect() as conn:
            c_count = conn.execute(text("SELECT COUNT(*) FROM customers")).scalar()
            p_count = conn.execute(text("SELECT COUNT(*) FROM products")).scalar()
            s_count = conn.execute(text("SELECT COUNT(*) FROM sales")).scalar()

            assert c_count == 1
            assert p_count == 1
            assert s_count == 1

    def test_load_quarantined_records(self, in_memory_engine: Engine):
        loader = PostgresLoader(engine=in_memory_engine)

        rejected_df = pd.DataFrame([{
            "source_system": "CSV",
            "source_record_id": "BAD-01",
            "quantity": -1,
            "rejection_reasons": ["Negative quantity violation"],
        }])

        count = loader.load_quarantined_records(run_id="TEST-RUN-1", df_rejected=rejected_df)
        assert count == 1

        with in_memory_engine.connect() as conn:
            q_count = conn.execute(text("SELECT COUNT(*) FROM quarantined_records")).scalar()
            assert q_count == 1
