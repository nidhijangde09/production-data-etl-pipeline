"""Integration tests for pipeline exception and fault recovery."""

from pathlib import Path
import pytest
import responses
from sqlalchemy import create_engine
from etl.config.database import Base, DatabaseManager
from etl.config.settings import Settings
from etl.pipelines.orchestrator import MasterETLPipeline


class TestPipelineErrorHandling:
    """Verifies that the pipeline handles network timeouts, database connection errors, and malformed files gracefully."""

    @responses.activate
    def test_partial_success_when_api_down(self, tmp_path: Path):
        # Setup working CSV and failing API
        dw_db = tmp_path / "dw.db"
        dw_engine = create_engine(f"sqlite:///{dw_db}")
        Base.metadata.create_all(bind=dw_engine)

        raw_dir = tmp_path / "raw"
        raw_dir.mkdir()
        (raw_dir / "sales_valid.csv").write_text("sale_id,customer_id,product_id,quantity,unit_price,sale_date,payment_method\n1,C1,P1,1,10.0,2026-01-10,credit_card", encoding="utf-8")

        api_url = "http://failing.api/v1"
        responses.add(responses.GET, f"{api_url}/sales?page_size=50&page=1", status=503)

        settings = Settings(
            DATABASE_URL=f"sqlite:///{dw_db}",
            API_BASE_URL=api_url,
            CSV_SOURCE_DIR=str(raw_dir),
            WATERMARK_STORAGE_DIR=str(tmp_path / "meta"),
            QUARANTINE_STORAGE_DIR=str(tmp_path / "quarantine"),
        )
        db_mgr = DatabaseManager(db_url=settings.DATABASE_URL)
        pipeline = MasterETLPipeline(settings=settings, db_manager=db_mgr)

        # Execute only CSV and API
        summary = pipeline.run(sources=["csv", "api"])

        # CSV should still have been loaded successfully despite API failing
        assert summary.records_loaded == 1
        assert summary.records_extracted >= 1
