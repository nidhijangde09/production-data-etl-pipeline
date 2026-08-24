"""Master ETL Pipeline Orchestrator coordinating extraction, transformation, DQ validation, and loading."""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
from etl.config.settings import Settings, get_settings
from etl.config.database import DatabaseManager, get_db_manager
from etl.extractors.csv_extractor import CSVExtractor
from etl.extractors.api_extractor import RestApiExtractor
from etl.extractors.db_extractor import RelationalDbExtractor
from etl.extractors.base import ExtractionResult
from etl.transformers.sales_transformer import UnifiedSalesTransformer
from etl.validators.quality_engine import DataQualityEngine
from etl.validators.post_load_validator import PostLoadValidator
from etl.loaders.postgres_loader import PostgresLoader
from etl.pipelines.watermark import WatermarkManager
from etl.models.contracts import QualityCheckResult, PipelineExecutionSummary
from etl.utils.logging import get_logger
from etl.utils.metrics import MetricsTracker


class MasterETLPipeline:
    """End-to-End multi-source ETL pipeline orchestrator."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        db_manager: Optional[DatabaseManager] = None,
        watermark_manager: Optional[WatermarkManager] = None,
    ):
        self.settings = settings or get_settings()
        self.db_manager = db_manager or get_db_manager()
        self.watermark_mgr = watermark_manager or WatermarkManager(self.settings.WATERMARK_STORAGE_DIR)

        # Components
        self.csv_extractor = CSVExtractor(source_name="CSV_SALES")
        self.api_extractor = RestApiExtractor(
            base_url=self.settings.API_BASE_URL,
            source_name="REST_API_CRM",
            timeout=self.settings.API_TIMEOUT_SECONDS,
            max_retries=self.settings.API_MAX_RETRIES,
        )
        self.db_extractor = RelationalDbExtractor(
            connection_url=self.settings.SOURCE_DB_URL,
            source_name="LEGACY_RDBMS",
        )
        self.transformer = UnifiedSalesTransformer()
        self.dq_engine = DataQualityEngine()
        self.loader = PostgresLoader(engine=self.db_manager.engine)
        self.post_load_validator = PostLoadValidator(engine=self.db_manager.engine)

    def extract_all_sources(
        self,
        sources: Optional[List[str]] = None,
        incremental: bool = True,
        logger: Any = None,
    ) -> List[Tuple[str, ExtractionResult]]:
        """Extract data from selected sources respecting watermarks."""
        active_sources = [s.lower() for s in (sources or ["csv", "api", "db"])]
        results: List[Tuple[str, ExtractionResult]] = []

        # 1. Source A: CSV
        if "csv" in active_sources:
            try:
                res = self.csv_extractor.extract(
                    source_dir=self.settings.CSV_SOURCE_DIR,
                    pattern=self.settings.CSV_FILE_PATTERN,
                )
                results.append(("CSV", res))
            except Exception as exc:
                if logger:
                    logger.error(f"CSV Extraction failed: {exc}", extra={"stage": "extract", "source": "CSV"})
                results.append(("CSV", ExtractionResult("CSV", pd.DataFrame(), 0, is_successful=False, error_message=str(exc))))

        # 2. Source B: REST API
        if "api" in active_sources or "crm" in active_sources:
            watermark = self.watermark_mgr.get_watermark("REST_API_CRM") if incremental else None
            try:
                res = self.api_extractor.extract(
                    endpoint="sales",
                    watermark=watermark,
                    page_size=self.settings.API_PAGE_SIZE,
                )
                results.append(("REST_API", res))
            except Exception as exc:
                if logger:
                    logger.error(f"REST API Extraction failed: {exc}", extra={"stage": "extract", "source": "REST_API"})
                results.append(("REST_API", ExtractionResult("REST_API", pd.DataFrame(), 0, is_successful=False, error_message=str(exc))))

        # 3. Source C: Legacy Relational Database
        if "db" in active_sources or "legacy" in active_sources or "rdbms" in active_sources:
            watermark = self.watermark_mgr.get_watermark("LEGACY_RDBMS") if incremental else None
            try:
                res = self.db_extractor.extract(
                    table_name="legacy_orders",
                    watermark_column="last_modified_at",
                    watermark_value=watermark,
                )
                results.append(("LEGACY_DB", res))
            except Exception as exc:
                if logger:
                    logger.error(f"DB Extraction failed: {exc}", extra={"stage": "extract", "source": "LEGACY_DB"})
                results.append(("LEGACY_DB", ExtractionResult("LEGACY_DB", pd.DataFrame(), 0, is_successful=False, error_message=str(exc))))

        return results

    def run(
        self,
        sources: Optional[List[str]] = None,
        full_refresh: bool = False,
        dry_run: bool = False,
        pipeline_run_id: Optional[str] = None,
    ) -> PipelineExecutionSummary:
        """Execute complete master ETL pipeline."""
        run_id = pipeline_run_id or f"RUN-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
        logger = get_logger("etl.orchestrator", pipeline_run_id=run_id, stage="init")
        metrics = MetricsTracker(run_id=run_id, pipeline_name="master_sales_etl")

        logger.info(
            f"=== Starting ETL Pipeline Run [{run_id}] (Sources: {sources or 'ALL'}, FullRefresh: {full_refresh}, DryRun: {dry_run}) ===",
            extra={"stage": "init"},
        )

        if full_refresh:
            self.watermark_mgr.reset_watermark()

        all_valid_dfs: List[pd.DataFrame] = []
        all_rejected_dfs: List[pd.DataFrame] = []
        all_dq_results: List[QualityCheckResult] = []
        new_watermarks: Dict[str, str] = {}

        try:
            # Step 1: Ensure Target Database Schema Exists
            if not dry_run:
                with metrics.time_stage("schema_init"):
                    self.db_manager.create_all_tables()

            # Step 2: Extraction
            with metrics.time_stage("extract"):
                extraction_outputs = self.extract_all_sources(
                    sources=sources,
                    incremental=not full_refresh,
                    logger=logger,
                )

            for src_label, ext_res in extraction_outputs:
                metrics.records_extracted += ext_res.records_extracted
                if ext_res.watermark_value:
                    new_watermarks[ext_res.source_system] = ext_res.watermark_value

                raw_df = ext_res.dataframe
                if raw_df.empty:
                    continue

                # Step 3: Transformation
                with metrics.time_stage(f"transform_{src_label.lower()}"):
                    transformed_df = self.transformer.transform(raw_df, source_system=src_label)
                    metrics.records_transformed += len(transformed_df)

                # Step 4: Data Quality Validation
                with metrics.time_stage(f"validate_{src_label.lower()}"):
                    df_valid, df_rejected, dq_results = self.dq_engine.validate(
                        transformed_df,
                        source_name=src_label,
                    )
                    all_dq_results.extend(dq_results)

                    if not df_valid.empty:
                        all_valid_dfs.append(df_valid)
                        metrics.records_valid += len(df_valid)

                    if not df_rejected.empty:
                        all_rejected_dfs.append(df_rejected)
                        metrics.records_rejected += len(df_rejected)

            # Consolidate Valid and Rejected sets
            consolidated_valid = pd.concat(all_valid_dfs, ignore_index=True) if all_valid_dfs else pd.DataFrame()
            consolidated_rejected = pd.concat(all_rejected_dfs, ignore_index=True) if all_rejected_dfs else pd.DataFrame()

            # Step 5: Quarantining Invalid Records
            if not consolidated_rejected.empty:
                # Store locally in quarantine JSON file
                quarantine_file = self.settings.quarantine_path / f"quarantined_{run_id}.json"
                rejected_records_json = consolidated_rejected.to_dict(orient="records")
                with open(quarantine_file, "w", encoding="utf-8") as qf:
                    json.dump(rejected_records_json, qf, indent=2, default=str)

                if not dry_run:
                    self.loader.load_quarantined_records(run_id=run_id, df_rejected=consolidated_rejected)

            # Step 6: Loading Valid Data
            if dry_run:
                logger.info(
                    f"[DRY-RUN] Would have loaded {len(consolidated_valid)} records into PostgreSQL warehouse. Skipping DB modification.",
                    extra={"stage": "load", "records_processed": len(consolidated_valid)},
                )
                metrics.records_loaded = len(consolidated_valid)
            else:
                with metrics.time_stage("load"):
                    if not consolidated_valid.empty:
                        load_res = self.loader.load_sales(
                            df_valid=consolidated_valid,
                            batch_size=self.settings.PIPELINE_BATCH_SIZE,
                        )
                        if not load_res.is_successful:
                            raise RuntimeError(f"Database loading failed: {load_res.error_message}")
                        metrics.records_loaded = load_res.records_inserted
                        metrics.records_updated = load_res.records_updated

                    # Update persistent watermarks upon successful load
                    for src_sys, w_val in new_watermarks.items():
                        self.watermark_mgr.update_watermark(src_sys, w_val)

            # Step 7: Post-load integrity checks
            if not dry_run and not consolidated_valid.empty:
                with metrics.time_stage("post_load_validate"):
                    post_res = self.post_load_validator.validate_database_integrity(
                        expected_loaded_records=metrics.records_loaded
                    )
                    if not post_res["passed"]:
                        logger.warning(
                            f"Post-load validation detected discrepancies: {post_res['issues']}",
                            extra={"stage": "post_load_validate"},
                        )

            # Finalize status
            status = "SUCCESS"
            if metrics.records_rejected > 0 and metrics.records_loaded > 0:
                status = "PARTIAL_SUCCESS"
            elif metrics.records_extracted > 0 and metrics.records_loaded == 0:
                status = "FAILED"

            summary = metrics.finalize(status=status)
            summary.quality_checks = all_dq_results

            # Persist audit record in pipeline_runs & data_quality_results
            if not dry_run:
                self.loader.record_pipeline_run(
                    run_id=run_id,
                    pipeline_name=summary.pipeline_name,
                    status=summary.status,
                    start_time=summary.start_time,
                    end_time=summary.end_time,
                    duration_seconds=summary.duration_seconds,
                    records_extracted=summary.records_extracted,
                    records_transformed=summary.records_transformed,
                    records_valid=summary.records_valid,
                    records_rejected=summary.records_rejected,
                    records_loaded=summary.records_loaded,
                    records_updated=summary.records_updated,
                    quality_results=all_dq_results,
                )

            logger.info(
                f"=== Finished Pipeline Run [{run_id}]: Status={status}, Extracted={summary.records_extracted}, Loaded={summary.records_loaded}, Rejected={summary.records_rejected}, Duration={summary.duration_seconds}s ===",
                extra={"stage": "finalize"},
            )

            return summary

        except Exception as exc:
            logger.exception(f"Pipeline execution failed with unhandled exception: {exc}", extra={"stage": "error"})
            summary = metrics.finalize(status="FAILED", error_message=str(exc))
            summary.quality_checks = all_dq_results

            if not dry_run:
                try:
                    self.loader.record_pipeline_run(
                        run_id=run_id,
                        pipeline_name=summary.pipeline_name,
                        status="FAILED",
                        start_time=summary.start_time,
                        end_time=summary.end_time,
                        duration_seconds=summary.duration_seconds,
                        records_extracted=metrics.records_extracted,
                        records_transformed=metrics.records_transformed,
                        records_valid=metrics.records_valid,
                        records_rejected=metrics.records_rejected,
                        records_loaded=metrics.records_loaded,
                        records_updated=metrics.records_updated,
                        error_message=str(exc),
                        quality_results=all_dq_results,
                    )
                except Exception:
                    pass

            return summary
