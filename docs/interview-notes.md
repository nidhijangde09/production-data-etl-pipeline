# Technical Interview Notes: Production Data ETL Pipeline

## 1. Executive Summary Pitches

### 60-Second Explanation:
> "I built a production-grade modular Python ETL pipeline that ingests data from CSV files, a paginated REST API, and a legacy relational database into a PostgreSQL reporting warehouse. The system features multi-encoding fallback, exponential backoff retries, and timestamp-based high-watermarking for incremental loads. Before loading, data flows through a declarative Data Quality Engine that enforces null checks, uniqueness, numeric ranges, and date boundaries, cleanly routing invalid rows to a dead-letter quarantine table with specific failure reasons. Valid data is loaded using batched, idempotent PostgreSQL upserts (`ON CONFLICT DO UPDATE`), followed by post-load referential integrity verification. The project has 40 automated tests with 85%+ real Pytest coverage, structured JSON logging with credential redaction, and full Docker containerization."

### 2-Minute Explanation:
> "In many real-world environments, backend systems inherit disparate data sources with varying quality, unstandardized timestamps, and schema drift. I designed this pipeline to solve that consolidation problem cleanly.
>
> The architecture is strictly decoupled into Extractor, Transformer, Validator, and Loader layers. The Extractor layer uses polymorphism via an abstract base class with implementations for CSV (handling encoding fallbacks and header sanitization), REST APIs (handling pagination and HTTP backoff retries), and Relational Databases (executing parameterized SQLAlchemy queries with watermark timestamp filtering).
>
> The transformation layer uses Pandas to standardize missing tokens, convert dates to UTC datetimes, normalize categorical payment methods, and compute business values like total transaction amounts.
>
> Rather than letting corrupt data crash the pipeline or slip silently into reporting tables, I implemented a Data Quality Engine. It evaluates rules for missing values, duplicates, out-of-range numerics, and future dates. Invalid records are partitioned into a quarantine table alongside a JSON array of specific check failure reasons.
>
> Finally, the PostgresLoader uses batched transactions with database-level upserts to ensure true idempotency: re-running the same data never duplicates rows. Post-load validation checks referential integrity and aggregate totals directly in PostgreSQL. The entire project is packaged with Click CLI, structured JSON logging, Docker Compose, and a 40-test Pytest suite with 85%+ coverage."

---

## 2. Likely Technical Interview Questions & Answers

### Q1: Why did you choose Pandas over PySpark or raw SQL?
**Answer:** "For single-node workloads with batch volumes under 10-20GB, Pandas delivers high-performance vectorized transformations in C without the heavy JVM, memory, and cluster coordination overhead of Spark. It allows developers to test transformations with sub-second feedback loops while maintaining readable, maintainable Python code."

### Q2: How do you handle idempotency in the pipeline?
**Answer:** "Idempotency is enforced at the database schema level using a compound natural key constraint on `(source_system, source_record_id)`. The loader executes batch `ON CONFLICT (source_system, source_record_id) DO UPDATE SET ...` queries. If the same source record is processed twice, PostgreSQL updates existing fields rather than creating duplicate rows. Furthermore, dimension records (`customers`, `products`) are upserted prior to fact table loading to guarantee foreign key integrity."

### Q3: How does your incremental processing work?
**Answer:** "We use a High-Watermark tracking pattern managed by `WatermarkManager`. For relational and API sources, the extractor queries only records where `last_modified_at > :watermark`. As records are processed, the maximum timestamp in the batch is captured. Only after the batch successfully commits to PostgreSQL is the watermark state persisted to `watermarks.json` and the `pipeline_runs` table. If a load fails, the watermark does not advance, preventing data loss."

### Q4: How are malformed records handled without crashing the pipeline?
**Answer:** "The `DataQualityEngine` runs declarative rules across all extracted DataFrames. It identifies failed row indices, attaches descriptive failure reasons to each row, and splits the dataset into `df_valid` and `df_rejected`. Valid rows proceed to PostgreSQL, while rejected rows are persisted to a `quarantined_records` table and timestamped JSON files. This ensures pipeline resilience and complete auditability for data steward remediation."

### Q5: How do you prevent sensitive credentials from leaking into logs?
**Answer:** "I implemented a `StructuredJsonFormatter` integrated with a regex sanitizer `redact_sensitive_data()`. It pattern-matches database URI connection strings (masking passwords between `:` and `@`) as well as explicit tokens, API keys, and bearer tokens, replacing them with `********` before writing log events to stdout or files."
