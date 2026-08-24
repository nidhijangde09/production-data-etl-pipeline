"""Metrics tracking and execution timing context utilities."""

import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Dict, Generator, Any
from etl.models.contracts import PipelineExecutionSummary


class MetricsTracker:
    """Collects and aggregates performance counters and row statistics during an ETL run."""

    def __init__(self, run_id: str, pipeline_name: str = "sales_consolidated_pipeline"):
        self.run_id = run_id
        self.pipeline_name = pipeline_name
        self.start_time: datetime = datetime.now(timezone.utc)
        self.end_time: datetime | None = None
        self.duration_seconds: float = 0.0
        self.status: str = "STARTED"
        self.error_message: str | None = None

        # Row counters
        self.records_extracted: int = 0
        self.records_transformed: int = 0
        self.records_valid: int = 0
        self.records_rejected: int = 0
        self.records_loaded: int = 0
        self.records_updated: int = 0

        # Stage timings
        self.stage_timings: Dict[str, float] = {}

    @contextmanager
    def time_stage(self, stage_name: str) -> Generator[None, None, None]:
        """Context manager to measure elapsed execution time for a pipeline stage."""
        start = time.perf_counter()
        try:
            yield
        finally:
            elapsed = time.perf_counter() - start
            self.stage_timings[stage_name] = round(elapsed, 4)

    def finalize(self, status: str = "SUCCESS", error_message: str | None = None) -> PipelineExecutionSummary:
        """Finalize metrics and compute total duration."""
        self.end_time = datetime.now(timezone.utc)
        self.duration_seconds = round((self.end_time - self.start_time).total_seconds(), 3)
        self.status = status
        self.error_message = error_message

        return PipelineExecutionSummary(
            run_id=self.run_id,
            pipeline_name=self.pipeline_name,
            status=self.status,
            start_time=self.start_time,
            end_time=self.end_time,
            duration_seconds=self.duration_seconds,
            records_extracted=self.records_extracted,
            records_transformed=self.records_transformed,
            records_valid=self.records_valid,
            records_rejected=self.records_rejected,
            records_loaded=self.records_loaded,
            records_updated=self.records_updated,
            error_message=self.error_message,
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert tracker status to dictionary."""
        return {
            "run_id": self.run_id,
            "status": self.status,
            "records_extracted": self.records_extracted,
            "records_valid": self.records_valid,
            "records_rejected": self.records_rejected,
            "records_loaded": self.records_loaded,
            "records_updated": self.records_updated,
            "duration_seconds": self.duration_seconds,
            "stage_timings": self.stage_timings,
        }
