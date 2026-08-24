"""SQLAlchemy declarative models for Target Data Warehouse and Pipeline Metadata."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    String,
    Integer,
    Numeric,
    DateTime,
    ForeignKey,
    Text,
    UniqueConstraint,
    Index,
    JSON,
)
from sqlalchemy.orm import relationship
from etl.config.database import Base


def utc_now() -> datetime:
    """Return timezone-aware current UTC datetime."""
    return datetime.now(timezone.utc)


class Customer(Base):
    """Customer dimension table."""

    __tablename__ = "customers"

    customer_id = Column(String(64), primary_key=True)
    customer_name = Column(String(255), nullable=False)
    customer_email = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    sales = relationship("Sale", back_populates="customer")


class Product(Base):
    """Product dimension table."""

    __tablename__ = "products"

    product_id = Column(String(64), primary_key=True)
    product_name = Column(String(255), nullable=False)
    category = Column(String(100), default="General")
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    sales = relationship("Sale", back_populates="product")


class Sale(Base):
    """Consolidated sales fact table."""

    __tablename__ = "sales"

    sale_id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    customer_id = Column(String(64), ForeignKey("customers.customer_id"), nullable=False)
    product_id = Column(String(64), ForeignKey("products.product_id"), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(12, 2), nullable=False)
    total_amount = Column(Numeric(14, 2), nullable=False)
    sale_date = Column(DateTime(timezone=True), nullable=False)
    payment_method = Column(String(50), nullable=False)
    source_system = Column(String(50), nullable=False)
    source_record_id = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    customer = relationship("Customer", back_populates="sales")
    product = relationship("Product", back_populates="sales")

    __table_args__ = (
        UniqueConstraint("source_system", "source_record_id", name="uq_sales_source_record"),
        Index("idx_sales_customer", "customer_id"),
        Index("idx_sales_product", "product_id"),
        Index("idx_sales_date", "sale_date"),
        Index("idx_sales_source", "source_system", "source_record_id"),
    )


class PipelineRun(Base):
    """Execution metadata and audit trail for pipeline executions."""

    __tablename__ = "pipeline_runs"

    run_id = Column(String(64), primary_key=True)
    pipeline_name = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)  # STARTED, SUCCESS, PARTIAL_SUCCESS, FAILED
    start_time = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    end_time = Column(DateTime(timezone=True), nullable=True)
    duration_seconds = Column(Numeric(10, 3), nullable=True)
    records_extracted = Column(Integer, default=0)
    records_transformed = Column(Integer, default=0)
    records_valid = Column(Integer, default=0)
    records_rejected = Column(Integer, default=0)
    records_loaded = Column(Integer, default=0)
    records_updated = Column(Integer, default=0)
    watermark_timestamp = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    quality_results = relationship("DataQualityResult", back_populates="pipeline_run", cascade="all, delete-orphan")


class DataQualityResult(Base):
    """Detailed audit metrics per quality rule evaluation."""

    __tablename__ = "data_quality_results"

    result_id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = Column(String(64), ForeignKey("pipeline_runs.run_id"), nullable=False)
    check_name = Column(String(100), nullable=False)
    source = Column(String(50), nullable=False)
    status = Column(String(20), nullable=False)  # PASS, WARNING, FAIL
    severity = Column(String(20), nullable=False)  # INFO, WARNING, ERROR, CRITICAL
    records_checked = Column(Integer, nullable=False)
    records_failed = Column(Integer, nullable=False)
    failure_rate = Column(Numeric(6, 4), nullable=False)
    failure_reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    pipeline_run = relationship("PipelineRun", back_populates="quality_results")

    __table_args__ = (
        Index("idx_dq_run_id", "run_id"),
        Index("idx_dq_check_name", "check_name"),
    )


class QuarantinedRecord(Base):
    """Quarantine store for bad/malformed records rejected by validation."""

    __tablename__ = "quarantined_records"

    quarantine_id = Column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = Column(String(64), nullable=False)
    source_system = Column(String(50), nullable=False)
    source_record_id = Column(String(100), nullable=True)
    raw_payload = Column(JSON, nullable=False)
    rejection_reasons = Column(JSON, nullable=False)  # List of error messages
    created_at = Column(DateTime(timezone=True), default=utc_now)

    __table_args__ = (
        Index("idx_quarantine_run", "run_id"),
        Index("idx_quarantine_source", "source_system"),
    )
