"""Pydantic data contracts for data transfer and validation."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Optional, Dict, List
from pydantic import BaseModel, Field, ConfigDict


class RawRecord(BaseModel):
    """Raw record representation prior to transformation."""

    model_config = ConfigDict(extra="allow")

    source_system: str
    source_record_id: Optional[str] = None
    extracted_at: datetime = Field(default_factory=datetime.now)
    payload: Dict[str, Any]


class NormalizedSaleRecord(BaseModel):
    """Normalized schema contract for sales fact data."""

    model_config = ConfigDict(from_attributes=True)

    sale_id: Optional[str] = None
    customer_id: str
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    product_id: str
    product_name: Optional[str] = None
    category: Optional[str] = "General"
    quantity: int
    unit_price: Decimal
    total_amount: Decimal
    sale_date: datetime
    payment_method: str
    source_system: str
    source_record_id: str


class QualityCheckResult(BaseModel):
    """Result from a single data-quality check rule."""

    check_name: str
    source: str
    status: str  # PASS, WARNING, FAIL
    severity: str  # INFO, WARNING, ERROR, CRITICAL
    records_checked: int
    records_failed: int
    failure_rate: float
    failure_reason: Optional[str] = None


class PipelineExecutionSummary(BaseModel):
    """Comprehensive pipeline execution summary and metrics."""

    run_id: str
    pipeline_name: str
    status: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    records_extracted: int = 0
    records_transformed: int = 0
    records_valid: int = 0
    records_rejected: int = 0
    records_loaded: int = 0
    records_updated: int = 0
    quality_checks: List[QualityCheckResult] = Field(default_factory=list)
    error_message: Optional[str] = None
