# Architecture Design Document

## 1. System Architecture Diagram

```mermaid
flowchart TD
    subgraph Sources [Multi-Source Ingestion Layer]
        S1[Source A: CSV Files\ndata/raw/sales_*.csv]
        S2[Source B: REST API\n/api/v1/sales]
        S3[Source C: Relational DB\nlegacy_orders]
    end

    subgraph Extract [Extraction Layer]
        E1[CSVExtractor\nEncoding Fallback & Header Clean]
        E2[RestApiExtractor\nBackoff Retries & Pagination]
        E3[RelationalDbExtractor\nWatermark Filtering]
    end

    subgraph Transform [Transformation Layer]
        T1[DataCleaner\nTrim & Standardize Missing Tokens]
        T2[DataNormalizer\nUTC ISO Dates, Enums, Numerics]
        T3[UnifiedSalesTransformer\nCanonical Mapping & Calculations]
    end

    subgraph Quality [Data Quality & Validation]
        Q1[DataQualityEngine]
        R1[Null Checks]
        R2[Duplicate Checks]
        R3[Numeric Range Checks]
        R4[Date Boundary Checks]
        R5[Categorical Enums]
    end

    subgraph Partition [Record Partitioning]
        V[Valid Records]
        INV[Invalid / Malformed Records]
    end

    subgraph Load [Loading & Target Data Warehouse]
        L1[PostgresLoader\nAtomic Batch Transactions]
        D1[(PostgreSQL DW\ncustomers Dimension)]
        D2[(PostgreSQL DW\nproducts Dimension)]
        D3[(PostgreSQL DW\nsales Fact)]
        QR[(PostgreSQL\nquarantined_records)]
        QF[data/quarantine/\nquarantined_*.json]
    end

    subgraph PostLoad [Post-Load Validation & Audit]
        PLV[PostLoadValidator\nReferential Integrity & Parity]
        WM[WatermarkManager\nHigh-Watermark Persistence]
        AUD[(PostgreSQL\npipeline_runs &\ndata_quality_results)]
    end

    S1 --> E1
    S2 --> E2
    S3 --> E3

    E1 --> T1
    E2 --> T1
    E3 --> T1

    T1 --> T2 --> T3
    T3 --> Q1
    Q1 --> R1 & R2 & R3 & R4 & R5

    Q1 --> V
    Q1 --> INV

    INV --> QR
    INV --> QF

    V --> L1
    L1 --> D1
    L1 --> D2
    L1 --> D3

    D3 --> PLV
    PLV --> WM
    PLV --> AUD
```

## 2. Core Components and Responsibilities

| Component | Responsibility | Implementation Details |
|---|---|---|
| `BaseExtractor` | Abstract extractor contract | Enforces standard `ExtractionResult` return type containing Pandas DataFrames. |
| `CSVExtractor` | CSV ingestion | Tries `utf-8`, `utf-8-sig`, `latin-1`, and `cp1252` encodings; strips bad headers. |
| `RestApiExtractor` | REST API ingestion | Uses `urllib3.util.Retry` with exponential backoff on HTTP 429/5xx status codes. |
| `RelationalDbExtractor`| Database ingestion | Executes parameterized SQLAlchemy queries with watermark filtering (`last_modified_at > :watermark`). |
| `DataCleaner` | Low-level string sanitization | Trims whitespace and normalizes missing string tokens (`NULL`, `N/A`, `nan`, empty strings). |
| `DataNormalizer` | Type and categorical normalization | Coerces UTC datetime strings, decimals, and standardizes payment methods. |
| `UnifiedSalesTransformer` | Domain mapping | Maps source-specific schema fields to canonical data warehouse columns; calculates `total_amount = quantity * unit_price`. |
| `DataQualityEngine` | Rule execution | Evaluates declarative rules and separates clean rows from quarantined rows with exact error reasons. |
| `PostgresLoader` | Target database loading | Executes batch upserts (`ON CONFLICT DO UPDATE`) within atomic database transactions. |
| `PostLoadValidator` | Post-load DB verification | Verifies zero orphaned records, zero duplicates in target table, and aggregate revenue parity. |
| `WatermarkManager` | Incremental state tracking | Atomically stores high-watermark timestamps in JSON metadata and database tables. |
| `MasterETLPipeline` | Pipeline orchestration | Coordinates end-to-end execution, error isolation, stopwatch metrics, and audit trail logging. |
