"""Shared Pytest fixtures for unit and integration testing."""

import json
from pathlib import Path
from typing import Generator
import pandas as pd
import pytest
from sqlalchemy import create_engine, Engine
from sqlalchemy.orm import sessionmaker, Session
from etl.config.database import Base, DatabaseManager
from etl.config.settings import Settings
from etl.pipelines.watermark import WatermarkManager


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """Fixture providing isolated Settings with temp paths."""
    meta_dir = tmp_path / "metadata"
    meta_dir.mkdir(parents=True, exist_ok=True)
    quarantine_dir = tmp_path / "quarantine"
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    csv_dir = tmp_path / "raw"
    csv_dir.mkdir(parents=True, exist_ok=True)

    return Settings(
        DATABASE_URL=f"sqlite:///{tmp_path / 'test_dw.db'}",
        SOURCE_DB_URL=f"sqlite:///{tmp_path / 'test_source.db'}",
        API_BASE_URL="http://mock-api.test/api/v1",
        CSV_SOURCE_DIR=str(csv_dir),
        WATERMARK_STORAGE_DIR=str(meta_dir),
        QUARANTINE_STORAGE_DIR=str(quarantine_dir),
        PIPELINE_BATCH_SIZE=100,
        LOG_LEVEL="DEBUG",
        LOG_FORMAT="json",
    )


@pytest.fixture
def in_memory_engine() -> Generator[Engine, None, None]:
    """In-memory SQLite engine for fast, isolated database testing."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def db_session(in_memory_engine: Engine) -> Generator[Session, None, None]:
    """Provide a transactional session over in-memory database."""
    SessionFactory = sessionmaker(bind=in_memory_engine)
    session = SessionFactory()
    yield session
    session.close()


@pytest.fixture
def watermark_mgr(tmp_path: Path) -> WatermarkManager:
    """Isolated WatermarkManager."""
    return WatermarkManager(storage_dir=tmp_path / "meta")


@pytest.fixture
def sample_raw_csv_df() -> pd.DataFrame:
    """Raw uncleaned CSV DataFrame fixture."""
    return pd.DataFrame([
        {
            "sale_id": "CSV-101",
            "customer_id": " CUST-01 ",
            "customer_name": "Alice Smith",
            "customer_email": "alice@example.com",
            "product_id": "PROD-01",
            "product_name": "Desk",
            "quantity": "2",
            "unit_price": "100.50",
            "sale_date": "2026-01-15 10:00:00",
            "payment_method": "credit_card",
        },
        {
            "sale_id": "CSV-102",
            "customer_id": "CUST-02",
            "customer_name": "Bob Jones",
            "customer_email": "NULL",
            "product_id": "PROD-02",
            "product_name": "Chair",
            "quantity": "1",
            "unit_price": "50.00",
            "sale_date": "2026-01-16 11:30:00",
            "payment_method": "paypal",
        },
    ])


@pytest.fixture
def sample_invalid_df() -> pd.DataFrame:
    """DataFrame containing rows violating distinct quality rules."""
    return pd.DataFrame([
        # Missing customer_id
        {
            "source_system": "CSV",
            "source_record_id": "INV-01",
            "customer_id": None,
            "product_id": "PROD-01",
            "quantity": 1,
            "unit_price": 10.0,
            "total_amount": 10.0,
            "sale_date": "2026-01-15 10:00:00",
            "payment_method": "CREDIT_CARD",
        },
        # Negative quantity
        {
            "source_system": "CSV",
            "source_record_id": "INV-02",
            "customer_id": "CUST-01",
            "product_id": "PROD-01",
            "quantity": -2,
            "unit_price": 10.0,
            "total_amount": -20.0,
            "sale_date": "2026-01-15 10:00:00",
            "payment_method": "CREDIT_CARD",
        },
        # Unrealistic future date
        {
            "source_system": "CSV",
            "source_record_id": "INV-03",
            "customer_id": "CUST-01",
            "product_id": "PROD-01",
            "quantity": 1,
            "unit_price": 10.0,
            "total_amount": 10.0,
            "sale_date": "2099-01-01 00:00:00",
            "payment_method": "CREDIT_CARD",
        },
        # Invalid payment method
        {
            "source_system": "CSV",
            "source_record_id": "INV-04",
            "customer_id": "CUST-01",
            "product_id": "PROD-01",
            "quantity": 1,
            "unit_price": 10.0,
            "total_amount": 10.0,
            "sale_date": "2026-01-15 10:00:00",
            "payment_method": "BITCOIN",
        },
    ])
