"""Relational database extractor using SQLAlchemy supporting incremental timestamp extraction."""

from typing import Any, Dict, Optional
import pandas as pd
from sqlalchemy import create_engine, text, Engine
from etl.extractors.base import BaseExtractor, ExtractionResult
from etl.utils.logging import get_logger

logger = get_logger(__name__)


class RelationalDbExtractor(BaseExtractor):
    """Extracts records from relational databases (PostgreSQL, SQLite, MySQL) using SQLAlchemy."""

    def __init__(self, connection_url: str, source_name: str = "LEGACY_RDBMS"):
        super().__init__(source_name=source_name)
        self.connection_url = connection_url
        self.engine: Engine = create_engine(self.connection_url, pool_pre_ping=True)

    def extract(
        self,
        query: Optional[str] = None,
        table_name: Optional[str] = None,
        watermark_column: Optional[str] = "last_modified_at",
        watermark_value: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> ExtractionResult:
        """Execute extraction query with optional incremental watermark filtering."""
        query_params = dict(params or {})

        if query:
            sql = query
        elif table_name:
            if watermark_column and watermark_value:
                sql = f"SELECT * FROM {table_name} WHERE {watermark_column} > :watermark ORDER BY {watermark_column} ASC"
                query_params["watermark"] = watermark_value
            else:
                sql = f"SELECT * FROM {table_name}"
        else:
            raise ValueError("Either 'query' or 'table_name' must be provided for DB extraction.")

        logger.info(
            f"Executing DB extraction query against {self.source_name} (Watermark: {watermark_value})",
            extra={"stage": "extract", "source": self.source_name},
        )

        try:
            with self.engine.connect() as conn:
                df = pd.read_sql(text(sql), conn, params=query_params)
        except Exception as exc:
            logger.error(
                f"Relational DB extraction failed: {exc}",
                extra={"stage": "extract", "source": self.source_name},
            )
            raise

        if not df.empty:
            df.columns = [col.strip().lower().replace(" ", "_").replace("-", "_") for col in df.columns]

        max_watermark: Optional[str] = None
        if not df.empty and watermark_column and watermark_column in df.columns:
            max_val = df[watermark_column].max()
            max_watermark = str(max_val) if pd.notna(max_val) else None

        logger.info(
            f"Relational DB extraction completed: {len(df)} records fetched",
            extra={"stage": "extract", "source": self.source_name, "records_processed": len(df)},
        )

        return ExtractionResult(
            source_system=self.source_name,
            dataframe=df,
            records_extracted=len(df),
            watermark_value=max_watermark,
            metadata={"watermark_column": watermark_column, "watermark_applied": watermark_value},
        )
