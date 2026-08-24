"""Integration tests for pipeline idempotency and upsert stability."""

from pathlib import Path
import pandas as pd
import pytest
from sqlalchemy import create_engine, text
from etl.config.database import Base, DatabaseManager
from etl.config.settings import Settings
from etl.pipelines.orchestrator import MasterETLPipeline
from etl.pipelines.watermark import WatermarkManager


class TestPipelineIdempotency:
    """Verifies that executing the pipeline multiple times with identical data preserves data integrity without duplicating rows."""

    def test_duplicate_run_maintains_exact_row_count(self, tmp_path: Path):
        dw_db = tmp_path / "dw.db"
        dw_engine = create_engine(f"sqlite:///{dw_db}")
        Base.metadata.create_all(bind=dw_engine)

        raw_dir = tmp_path / "raw"
        raw_dir.mkdir()
        csv_df = pd.DataFrame([
            {
                "sale_id": "ORD-100",
                "customer_id": "CUST-A",
                "customer_name": "Customer A",
                "product_id": "PROD-A",
                "product_name": "Item A",
                "quantity": 2,
                "unit_price": 50.0,
                "sale_date": "2026-01-10 10:00:00",
                "payment_method": "credit_card",
            },
            {
                "sale_id": "ORD-200",
                "customer_id": "CUST-B",
                "customer_name": "Customer B",
                "product_id": "PROD-B",
                "product_name": "Item B",
                "quantity": 1,
                "unit_price": 75.0,
                "sale_date": "2026-01-11 11:00:00",
                "payment_method": "paypal",
            },
        ])
        csv_df.to_csv(raw_dir / "sales_data.csv", index=False)

        settings = Settings(
            DATABASE_URL=f"sqlite:///{dw_db}",
            CSV_SOURCE_DIR=str(raw_dir),
            WATERMARK_STORAGE_DIR=str(tmp_path / "meta"),
            QUARANTINE_STORAGE_DIR=str(tmp_path / "quarantine"),
        )
        db_mgr = DatabaseManager(db_url=settings.DATABASE_URL)
        pipeline = MasterETLPipeline(settings=settings, db_manager=db_mgr)

        # Run 1
        summary1 = pipeline.run(sources=["csv"])
        assert summary1.records_loaded == 2

        with dw_engine.connect() as conn:
            initial_count = conn.execute(text("SELECT COUNT(*) FROM sales")).scalar()
            assert initial_count == 2

        # Run 2 (Same source data re-processed)
        summary2 = pipeline.run(sources=["csv"])
        assert summary2.records_loaded == 2

        with dw_engine.connect() as conn:
            final_count = conn.execute(text("SELECT COUNT(*) FROM sales")).scalar()
            # Assert count is still exactly 2 (no duplicate rows created)
            assert final_count == 2
