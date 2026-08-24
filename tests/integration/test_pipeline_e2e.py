"""End-to-End Integration tests for MasterETLPipeline."""

from pathlib import Path
import pandas as pd
import pytest
import responses
from sqlalchemy import create_engine, text, Engine
from etl.config.database import Base, DatabaseManager
from etl.config.settings import Settings
from etl.pipelines.orchestrator import MasterETLPipeline
from etl.pipelines.watermark import WatermarkManager


class TestMasterPipelineEndToEnd:
    """Integration test verifying full multi-source extraction, validation, and load cycle."""

    @responses.activate
    def test_full_pipeline_run_success(self, tmp_path: Path):
        # 1. Setup isolated Target and Source SQLite databases
        dw_db = tmp_path / "dw.db"
        src_db = tmp_path / "legacy.db"

        dw_engine = create_engine(f"sqlite:///{dw_db}")
        Base.metadata.create_all(bind=dw_engine)

        src_engine = create_engine(f"sqlite:///{src_db}")
        with src_engine.begin() as conn:
            conn.execute(text("CREATE TABLE legacy_orders (order_id TEXT, customer_id TEXT, sku_code TEXT, item_title TEXT, order_qty INT, price_each REAL, ordered_at TEXT, payment_type TEXT, last_modified_at TEXT)"))
            conn.execute(text("INSERT INTO legacy_orders VALUES ('LEG-1', 'CUST-L1', 'SKU-L1', 'Legacy Item', 2, 25.0, '2026-01-10 10:00:00', 'CREDIT_CARD', '2026-01-10 10:00:00')"))

        # 2. Setup CSV files
        raw_dir = tmp_path / "raw"
        raw_dir.mkdir()
        csv_df = pd.DataFrame([{
            "sale_id": "CSV-1",
            "customer_id": "CUST-C1",
            "customer_name": "CSV Customer",
            "product_id": "PROD-C1",
            "product_name": "CSV Item",
            "quantity": 1,
            "unit_price": 50.0,
            "sale_date": "2026-01-11 12:00:00",
            "payment_method": "paypal",
        }])
        csv_df.to_csv(raw_dir / "sales_sample.csv", index=False)

        # 3. Setup Mock REST API response
        api_url = "http://api.mock.local/v1"
        responses.add(
            responses.GET,
            f"{api_url}/sales?page_size=50&page=1",
            json={
                "data": [{
                    "transaction_id": "API-1",
                    "crm_cust_id": "CUST-A1",
                    "full_name": "API Customer",
                    "sku": "PROD-A1",
                    "item_name": "API Item",
                    "qty": 3,
                    "unit_cost": 30.0,
                    "transaction_timestamp": "2026-01-12T14:00:00Z",
                    "payment": "credit_card",
                }],
                "has_next": False,
            },
            status=200,
        )

        settings = Settings(
            DATABASE_URL=f"sqlite:///{dw_db}",
            SOURCE_DB_URL=f"sqlite:///{src_db}",
            API_BASE_URL=api_url,
            CSV_SOURCE_DIR=str(raw_dir),
            WATERMARK_STORAGE_DIR=str(tmp_path / "meta"),
            QUARANTINE_STORAGE_DIR=str(tmp_path / "quarantine"),
            PIPELINE_BATCH_SIZE=100,
        )

        db_mgr = DatabaseManager(db_url=settings.DATABASE_URL)
        watermark_mgr = WatermarkManager(storage_dir=settings.WATERMARK_STORAGE_DIR)

        pipeline = MasterETLPipeline(settings=settings, db_manager=db_mgr, watermark_manager=watermark_mgr)
        summary = pipeline.run()

        # Assertions
        assert summary.status == "SUCCESS"
        assert summary.records_extracted == 3  # 1 CSV + 1 API + 1 DB
        assert summary.records_valid == 3
        assert summary.records_rejected == 0
        assert summary.records_loaded == 3

        # Verify Data Warehouse Tables
        with dw_engine.connect() as conn:
            sales_rows = conn.execute(text("SELECT sale_id, customer_id, product_id, total_amount, source_system FROM sales")).fetchall()
            assert len(sales_rows) == 3

            sources = {r[4] for r in sales_rows}
            assert sources == {"CSV", "REST_API", "LEGACY_DB"}

            run_record = conn.execute(text("SELECT status, records_extracted, records_loaded FROM pipeline_runs WHERE run_id = :r"), {"r": summary.run_id}).fetchone()
            assert run_record[0] == "SUCCESS"
            assert run_record[1] == 3
            assert run_record[2] == 3
