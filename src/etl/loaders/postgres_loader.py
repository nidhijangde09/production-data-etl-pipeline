"""High-performance PostgreSQL batch loader with idempotent upsert logic and transaction management."""

import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
import pandas as pd
from sqlalchemy import text, Engine
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from etl.loaders.base import BaseLoader, LoadResult
from etl.models.schema import (
    Customer,
    Product,
    Sale,
    PipelineRun,
    DataQualityResult,
    QuarantinedRecord,
)
from etl.models.contracts import QualityCheckResult
from etl.utils.logging import get_logger

logger = get_logger(__name__)


class PostgresLoader(BaseLoader):
    """Batched, idempotent database loader for PostgreSQL (and SQLite test compatibility)."""

    def __init__(self, engine: Engine):
        self.engine = engine
        self.is_postgres = "postgres" in engine.dialect.name.lower()

    def _upsert_customers(self, conn: Any, df: pd.DataFrame) -> None:
        """Extract and upsert unique customer records to fulfill foreign keys."""
        if df.empty or "customer_id" not in df.columns:
            return

        cust_cols = ["customer_id"]
        if "customer_name" in df.columns:
            cust_cols.append("customer_name")
        if "customer_email" in df.columns:
            cust_cols.append("customer_email")

        cust_df = (
            df[cust_cols]
            .dropna(subset=["customer_id"])
            .drop_duplicates(subset=["customer_id"])
            .copy()
        )
        if cust_df.empty:
            return

        now = datetime.now(timezone.utc)
        records = []
        for _, row in cust_df.iterrows():
            c_name = row.get("customer_name")
            if pd.isna(c_name) or not c_name:
                c_name = f"Customer {row['customer_id']}"
            c_email = row.get("customer_email")
            if pd.isna(c_email) or not c_email:
                c_email = None

            records.append({
                "customer_id": str(row["customer_id"]),
                "customer_name": str(c_name),
                "customer_email": str(c_email) if c_email else None,
                "updated_at": now,
            })

        if not records:
            return

        if self.is_postgres:
            stmt = pg_insert(Customer).values(records)
            upsert_stmt = stmt.on_conflict_do_update(
                index_elements=["customer_id"],
                set_={
                    "customer_name": stmt.excluded.customer_name,
                    "customer_email": stmt.excluded.customer_email,
                    "updated_at": stmt.excluded.updated_at,
                },
            )
        else:
            stmt = sqlite_insert(Customer).values(records)
            upsert_stmt = stmt.on_conflict_do_update(
                index_elements=["customer_id"],
                set_={
                    "customer_name": stmt.excluded.customer_name,
                    "customer_email": stmt.excluded.customer_email,
                    "updated_at": stmt.excluded.updated_at,
                },
            )

        conn.execute(upsert_stmt)

    def _upsert_products(self, conn: Any, df: pd.DataFrame) -> None:
        """Extract and upsert unique product records to fulfill foreign keys."""
        if df.empty or "product_id" not in df.columns:
            return

        prod_cols = ["product_id"]
        if "product_name" in df.columns:
            prod_cols.append("product_name")
        if "category" in df.columns:
            prod_cols.append("category")

        prod_df = (
            df[prod_cols]
            .dropna(subset=["product_id"])
            .drop_duplicates(subset=["product_id"])
            .copy()
        )
        if prod_df.empty:
            return

        now = datetime.now(timezone.utc)
        records = []
        for _, row in prod_df.iterrows():
            p_name = row.get("product_name")
            if pd.isna(p_name) or not p_name:
                p_name = f"Product {row['product_id']}"
            p_cat = row.get("category")
            if pd.isna(p_cat) or not p_cat:
                p_cat = "General"

            records.append({
                "product_id": str(row["product_id"]),
                "product_name": str(p_name),
                "category": str(p_cat),
                "updated_at": now,
            })

        if not records:
            return

        if self.is_postgres:
            stmt = pg_insert(Product).values(records)
            upsert_stmt = stmt.on_conflict_do_update(
                index_elements=["product_id"],
                set_={
                    "product_name": stmt.excluded.product_name,
                    "category": stmt.excluded.category,
                    "updated_at": stmt.excluded.updated_at,
                },
            )
        else:
            stmt = sqlite_insert(Product).values(records)
            upsert_stmt = stmt.on_conflict_do_update(
                index_elements=["product_id"],
                set_={
                    "product_name": stmt.excluded.product_name,
                    "category": stmt.excluded.category,
                    "updated_at": stmt.excluded.updated_at,
                },
            )

        conn.execute(upsert_stmt)

    def load_sales(self, df_valid: pd.DataFrame, batch_size: int = 500) -> LoadResult:
        """Idempotently batch upsert normalized sales records into target PostgreSQL warehouse."""
        if df_valid.empty:
            return LoadResult(
                records_received=0,
                records_inserted=0,
                records_updated=0,
                records_rejected=0,
                is_successful=True,
            )

        records_received = len(df_valid)
        inserted_count = 0
        updated_count = 0
        now = datetime.now(timezone.utc)

        logger.info(
            f"Loading {records_received} valid sales records into data warehouse (batch size: {batch_size})",
            extra={"stage": "load", "records_processed": records_received},
        )

        try:
            with self.engine.begin() as conn:
                # 1. Upsert dimension records first (ensures foreign key satisfaction)
                self._upsert_customers(conn, df_valid)
                self._upsert_products(conn, df_valid)

                # 2. Process sales batches
                for i in range(0, records_received, batch_size):
                    batch_df = df_valid.iloc[i : i + batch_size]
                    batch_records: List[Dict[str, Any]] = []

                    for _, row in batch_df.iterrows():
                        sale_dt = row["sale_date"]
                        if isinstance(sale_dt, str):
                            sale_dt = datetime.fromisoformat(sale_dt)
                        elif hasattr(sale_dt, "to_pydatetime"):
                            sale_dt = sale_dt.to_pydatetime()

                        batch_records.append({
                            "sale_id": str(row.get("sale_id", uuid.uuid4())),
                            "customer_id": str(row["customer_id"]),
                            "product_id": str(row["product_id"]),
                            "quantity": int(row["quantity"]),
                            "unit_price": Decimal(str(row["unit_price"])),
                            "total_amount": Decimal(str(row["total_amount"])),
                            "sale_date": sale_dt,
                            "payment_method": str(row["payment_method"]),
                            "source_system": str(row["source_system"]),
                            "source_record_id": str(row["source_record_id"]),
                            "updated_at": now,
                        })

                    if not batch_records:
                        continue

                    # Upsert on conflict of natural key: (source_system, source_record_id)
                    if self.is_postgres:
                        stmt = pg_insert(Sale).values(batch_records)
                        upsert_stmt = stmt.on_conflict_do_update(
                            constraint="uq_sales_source_record",
                            set_={
                                "customer_id": stmt.excluded.customer_id,
                                "product_id": stmt.excluded.product_id,
                                "quantity": stmt.excluded.quantity,
                                "unit_price": stmt.excluded.unit_price,
                                "total_amount": stmt.excluded.total_amount,
                                "sale_date": stmt.excluded.sale_date,
                                "payment_method": stmt.excluded.payment_method,
                                "updated_at": stmt.excluded.updated_at,
                            },
                        )
                    else:
                        stmt = sqlite_insert(Sale).values(batch_records)
                        upsert_stmt = stmt.on_conflict_do_update(
                            index_elements=["source_system", "source_record_id"],
                            set_={
                                "customer_id": stmt.excluded.customer_id,
                                "product_id": stmt.excluded.product_id,
                                "quantity": stmt.excluded.quantity,
                                "unit_price": stmt.excluded.unit_price,
                                "total_amount": stmt.excluded.total_amount,
                                "sale_date": stmt.excluded.sale_date,
                                "payment_method": stmt.excluded.payment_method,
                                "updated_at": stmt.excluded.updated_at,
                            },
                        )

                    conn.execute(upsert_stmt)
                    inserted_count += len(batch_records)

            logger.info(
                f"Successfully loaded {inserted_count} records to PostgreSQL warehouse.",
                extra={"stage": "load", "records_processed": inserted_count},
            )

            return LoadResult(
                records_received=records_received,
                records_inserted=inserted_count,
                records_updated=updated_count,
                records_rejected=0,
                is_successful=True,
            )

        except Exception as exc:
            logger.error(
                f"PostgreSQL batch load failed, transaction rolled back: {exc}",
                extra={"stage": "load"},
            )
            return LoadResult(
                records_received=records_received,
                records_inserted=0,
                records_updated=0,
                records_rejected=records_received,
                is_successful=False,
                error_message=str(exc),
            )

    def load_quarantined_records(self, run_id: str, df_rejected: pd.DataFrame) -> int:
        """Store rejected records with reasons into quarantined_records table."""
        if df_rejected.empty:
            return 0

        quarantine_records: List[Dict[str, Any]] = []
        for _, row in df_rejected.iterrows():
            row_dict = row.to_dict()
            # Extract rejection reasons and remove non-serializable objects
            reasons = row_dict.pop("rejection_reasons", ["Unknown validation failure"])
            source_sys = str(row_dict.get("source_system", "UNKNOWN"))
            source_rec_id = str(row_dict.get("source_record_id", ""))

            # Sanitize json payload
            sanitized_payload = {
                k: (str(v) if pd.notna(v) and hasattr(v, "isoformat") else (None if pd.isna(v) else v))
                for k, v in row_dict.items()
            }

            quarantine_records.append({
                "quarantine_id": str(uuid.uuid4()),
                "run_id": run_id,
                "source_system": source_sys,
                "source_record_id": source_rec_id or None,
                "raw_payload": sanitized_payload,
                "rejection_reasons": reasons if isinstance(reasons, list) else [str(reasons)],
                "created_at": datetime.now(timezone.utc),
            })

        try:
            with self.engine.begin() as conn:
                conn.execute(
                    QuarantinedRecord.__table__.insert(),
                    quarantine_records,
                )
            logger.info(
                f"Quarantined {len(quarantine_records)} invalid records in database.",
                extra={"stage": "quarantine", "records_processed": len(quarantine_records)},
            )
            return len(quarantine_records)
        except Exception as exc:
            logger.error(f"Failed to persist quarantined records: {exc}", extra={"stage": "quarantine"})
            return 0

    def record_pipeline_run(
        self,
        run_id: str,
        pipeline_name: str,
        status: str,
        start_time: datetime,
        end_time: Optional[datetime],
        duration_seconds: Optional[float],
        records_extracted: int,
        records_transformed: int,
        records_valid: int,
        records_rejected: int,
        records_loaded: int,
        records_updated: int,
        watermark_timestamp: Optional[datetime] = None,
        error_message: Optional[str] = None,
        quality_results: Optional[List[QualityCheckResult]] = None,
    ) -> None:
        """Persist execution audit trail into pipeline_runs and data_quality_results tables."""
        try:
            with self.engine.begin() as conn:
                run_record = {
                    "run_id": run_id,
                    "pipeline_name": pipeline_name,
                    "status": status,
                    "start_time": start_time,
                    "end_time": end_time,
                    "duration_seconds": duration_seconds,
                    "records_extracted": records_extracted,
                    "records_transformed": records_transformed,
                    "records_valid": records_valid,
                    "records_rejected": records_rejected,
                    "records_loaded": records_loaded,
                    "records_updated": records_updated,
                    "watermark_timestamp": watermark_timestamp,
                    "error_message": error_message,
                    "created_at": datetime.now(timezone.utc),
                }

                # Upsert pipeline_run entry
                if self.is_postgres:
                    stmt = pg_insert(PipelineRun).values([run_record])
                    upsert_stmt = stmt.on_conflict_do_update(
                        index_elements=["run_id"],
                        set_={k: stmt.excluded[k] for k in run_record.keys() if k != "run_id"},
                    )
                else:
                    stmt = sqlite_insert(PipelineRun).values([run_record])
                    upsert_stmt = stmt.on_conflict_do_update(
                        index_elements=["run_id"],
                        set_={k: stmt.excluded[k] for k in run_record.keys() if k != "run_id"},
                    )
                conn.execute(upsert_stmt)

                # Persist quality results
                if quality_results:
                    dq_records = [
                        {
                            "result_id": str(uuid.uuid4()),
                            "run_id": run_id,
                            "check_name": qr.check_name,
                            "source": qr.source,
                            "status": qr.status,
                            "severity": qr.severity,
                            "records_checked": qr.records_checked,
                            "records_failed": qr.records_failed,
                            "failure_rate": Decimal(str(qr.failure_rate)),
                            "failure_reason": qr.failure_reason,
                            "created_at": datetime.now(timezone.utc),
                        }
                        for qr in quality_results
                    ]
                    conn.execute(DataQualityResult.__table__.insert(), dq_records)

        except Exception as exc:
            logger.error(f"Failed to record pipeline run metadata: {exc}", extra={"stage": "metadata"})
