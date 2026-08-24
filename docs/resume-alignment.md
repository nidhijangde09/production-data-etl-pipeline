# Resume Alignment Document

This document maps every resume bullet point claim to the actual concrete files and modules implemented in the codebase.

---

### Claim 1:
> *"Built a modular Python ETL pipeline to ingest data from CSV files, REST APIs, and relational databases into PostgreSQL."*

- **CSV Ingestion Module**: [`src/etl/extractors/csv_extractor.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/extractors/csv_extractor.py) (implements encoding detection, empty file checks, header sanitization)
- **REST API Ingestion Module**: [`src/etl/extractors/api_extractor.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/extractors/api_extractor.py) (implements pagination, status checking, exponential backoff retries)
- **Relational DB Ingestion Module**: [`src/etl/extractors/db_extractor.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/extractors/db_extractor.py) (implements parameterized SQLAlchemy queries with timestamp filtering)
- **PostgreSQL Target Loading**: [`src/etl/loaders/postgres_loader.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/loaders/postgres_loader.py) (implements batch upsert `ON CONFLICT DO UPDATE` and dimensional loading)
- **Master Orchestrator**: [`src/etl/pipelines/orchestrator.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/pipelines/orchestrator.py)

---

### Claim 2:
> *"Implemented reusable extraction, transformation, validation, and loading modules using Python and Pandas."*

- **Abstract Base Extractor**: [`src/etl/extractors/base.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/extractors/base.py)
- **Data Cleaner & Sanitizer**: [`src/etl/transformers/cleaner.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/transformers/cleaner.py)
- **Data Normalizer & Coercion**: [`src/etl/transformers/normalizer.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/transformers/normalizer.py)
- **Domain Sales Transformer**: [`src/etl/transformers/sales_transformer.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/transformers/sales_transformer.py)
- **Abstract Base Loader**: [`src/etl/loaders/base.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/loaders/base.py)

---

### Claim 3:
> *"Added automated data-quality checks for missing values, duplicates, invalid types, and business-rule violations."*

- **Data Quality Engine**: [`src/etl/validators/quality_engine.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/validators/quality_engine.py)
- **Missing Value Check**: `NullValueCheck` in [`src/etl/validators/rules.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/validators/rules.py)
- **Duplicate Check**: `DuplicateCheck` on `(source_system, source_record_id)` in [`src/etl/validators/rules.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/validators/rules.py)
- **Numeric & Range Checks**: `NumericRangeCheck` (`quantity > 0`, `unit_price >= 0`) in [`src/etl/validators/rules.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/validators/rules.py)
- **Date & Future Bounds Check**: `ValidDateCheck` in [`src/etl/validators/rules.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/validators/rules.py)
- **Categorical Allowed Values**: `CategoricalMembershipCheck` in [`src/etl/validators/rules.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/validators/rules.py)
- **Dead-Letter Quarantine Persistence**: `load_quarantined_records()` in [`src/etl/loaders/postgres_loader.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/loaders/postgres_loader.py)

---

### Claim 4:
> *"Implemented structured logging, exception handling, and incremental processing to improve pipeline reliability."*

- **Structured JSON Logging & Redaction**: [`src/etl/utils/logging.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/utils/logging.py) (structured logs with `pipeline_run_id`, stage, record count, execution time, and secret masking)
- **Incremental Watermark Manager**: [`src/etl/pipelines/watermark.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/pipelines/watermark.py) (persistent state in `data/metadata/watermarks.json` and DB)
- **Fault Recovery & Partial Success Handling**: `run()` in [`src/etl/pipelines/orchestrator.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/pipelines/orchestrator.py)
- **Post-Load Sanity Checks**: [`src/etl/validators/post_load_validator.py`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/src/etl/validators/post_load_validator.py)

---

### Claim 5:
> *"Added Pytest coverage for transformation, validation, and database-loading logic."*

- **Unit Tests**: [`tests/unit/`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/tests/unit) (`test_extractors.py`, `test_transformers.py`, `test_validators.py`, `test_loaders.py`, `test_incremental.py`, `test_logging.py`, `test_database.py`, `test_cli.py`, `test_post_load_validator.py`)
- **Integration Tests**: [`tests/integration/`](file:///d:/Nidhi-Projects/production-data-etl-pipeline/tests/integration) (`test_pipeline_e2e.py`, `test_idempotency.py`, `test_error_handling.py`)
- **Actual Pytest Coverage**: **85.53%** line & branch coverage (40 tests, 0 failures).
