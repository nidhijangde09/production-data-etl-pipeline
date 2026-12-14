# Production Data ETL Pipeline

A modular Python ETL project that consolidates operational sales data
from CSV files, REST APIs, and relational databases into PostgreSQL. The
pipeline standardizes records, applies data-quality rules, quarantines
invalid rows, loads valid records with idempotent upserts, and records
execution metadata for audit and reporting.

> **Project domain:** Synthetic e-commerce / retail operations data.
> This repository demonstrates transferable data-engineering and
> data-quality practices; it is not a pharmaceutical manufacturing
> system and does not claim GMP/GxP compliance.

## Project objectives

-   Ingest data from multiple source types: CSV, REST API, and
    relational databases.
-   Clean and standardize incoming records with Python and Pandas.
-   Apply configurable data-quality checks and isolate rejected records
    with reasons.
-   Load customer and product dimensions plus sales facts into
    PostgreSQL.
-   Support incremental processing through watermarks and repeatable
    upserts.
-   Validate loaded data and retain pipeline execution / quality
    metadata.
-   Provide a Power BI monitoring layer for operational and data-quality
    reporting.

## Architecture

``` text
CSV files       REST API       Relational DB
    \              |                /
     +-------------+---------------+
                   |
          Python extraction layer
                   |
        Pandas cleaning / mapping
                   |
          Data-quality validation
             /             \
      Valid rows        Rejected rows
          |                  |
   PostgreSQL DW       Quarantine store
          |                  |
          +--------+---------+
                   |
       Power BI monitoring model
       - Sales & source trends
       - Pipeline execution
       - Data-quality outcomes
```

## Technology stack

  Area                      Tools
  ------------------------- ----------------------------------------------
  Programming               Python 3.12+, Pandas, NumPy
  Ingestion                 CSV, Requests / REST API, SQLAlchemy
  Database                  PostgreSQL
  Validation                Project validation rules, Pytest
  Orchestration / runtime   CLI, Docker, Docker Compose
  BI                        Microsoft Power BI Desktop, Power Query, DAX

## Data model

The PostgreSQL warehouse is documented around these core tables:

-   `customers` --- customer dimension.
-   `products` --- product dimension.
-   `sales` --- sales fact table.
-   `pipeline_runs` --- pipeline execution history and row-count/status
    metrics.
-   `data_quality_results` --- check-level validation outcomes.
-   `quarantined_records` --- rejected records and validation reasons.

The `sales` fact table includes `sale_id`, `customer_id`, `product_id`,
`quantity`, `unit_price`, `total_amount`, `sale_date`, `payment_method`,
`source_system`, and `source_record_id`.

## Data-quality controls

The project documentation describes checks for:

-   Required / null values.
-   Duplicate source records.
-   Positive quantity and non-negative price / amount.
-   Valid sale dates.
-   Allowed payment-method categories.
-   Post-load referential integrity and duplicate-key checks.

Invalid records are kept separately with their validation failure
reasons rather than being silently loaded into the reporting fact table.

## Setup

### Prerequisites

-   Python 3.12+
-   Docker Desktop with Docker Compose, or a compatible local PostgreSQL
    instance

### Clone and install

``` bash
git clone https://github.com/nidhijangde09/production-data-etl-pipeline.git
cd production-data-etl-pipeline

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
pip install -e .
```

### Configure environment

Copy `.env.example` to `.env` and configure the database / API settings
for your environment. Do not commit `.env` or real credentials.

``` powershell
# Windows PowerShell
Copy-Item .env.example .env
```

``` bash
# macOS / Linux
# cp .env.example .env
```

### Start the Docker environment

``` bash
docker compose up --build
```

### Run the pipeline

``` bash
python -m etl seed
python -m etl run
python -m etl status
python -m etl quarantine --limit 10
```

For a validation-only run:

``` bash
python -m etl run --dry-run
```

To run tests:

``` bash
pytest -v --cov=src/etl --cov-report=term-missing
```

Use the repository's current CLI help (`python -m etl --help`) if
command options differ in your checked-out version.

## Power BI dashboard

The dashboard preview below illustrates the intended monitoring
experience for the ETL pipeline, including source-data quality checks,
the validation and quarantine flow, PostgreSQL warehouse monitoring, and
pipeline analytics.

### Dashboard preview

```{=html}
<p align="center">
```
`<img src="docs/images/etl-pipeline-dashboard.png" alt="Enterprise Data Quality and ETL Pipeline Monitor dashboard preview" width="100%">`{=html}
```{=html}
</p>
```
*Design preview only. The displayed graphics are illustrative and are
not connected to live database metrics.*
## Power BI dashboard

The dashboard preview below illustrates the intended monitoring experience for the ETL pipeline, including source-data quality checks, the validation and quarantine flow, PostgreSQL warehouse monitoring, and pipeline analytics.

### Dashboard preview

<p align="center">
  <img src="./docs/images/etl-pipeline-dashboard.png" alt="Enterprise Data Quality and ETL Pipeline Monitor dashboard preview" width="100%">
</p>

*Design preview only. The displayed graphics are illustrative and are not connected to live database metrics.*

### Dashboard features

1. **Raw Data & Quality Checks** — quality score, validation failures, missing values, and duplicate detection.
2. **ETL Pipeline Monitoring** — extraction, staging, cleaning, validation, quarantine, and PostgreSQL batch upserts.
3. **PostgreSQL Warehouse** — loaded records, quarantined records, and post-load validation.
4. **Pipeline Analytics** — raw versus loaded records, execution history, and data-quality outcomes.

### Dashboard pages

1. **Executive Overview** — sales, transaction volume, average order value, revenue trend, and source contribution.
2. **Pipeline Monitoring** — run count, success / partial-success / failed runs, extracted / loaded / rejected rows, and run duration (where available).
3. **Data Quality** — accepted vs. quarantined records, rejection rate, and failure reasons (where the corresponding columns are exposed).
4. **Source Analysis** — sales and record volume by source system, payment method, product, and date.

A Power BI implementation starter kit is included in [`powerbi/`](powerbi/README.md). It defines the PostgreSQL connection approach, suggested model relationships, DAX measures, dashboard pages, and a theme.

> The Power BI folder is a build-ready implementation guide and reusable assets, not a compiled `.pbix` file. Open Power BI Desktop, connect to your PostgreSQL instance, apply the model and measures, then save the report as `.pbix`. Exact column names in audit tables should be checked against your actual database schema before adding those visuals.

## Important interpretation notes

-   Sales metrics describe the project's synthetic retail dataset, not
    manufacturing batches or pharmaceutical process performance.
-   A high data-quality pass rate is not proof of GMP/GxP compliance.
-   Do not publish database passwords, API tokens, customer personal
    data, or production connection strings.
-   Only report test counts, coverage, and performance figures after
    rerunning the relevant commands and confirming the current output.

## Repository

GitHub: https://github.com/nidhijangde09/production-data-etl-pipeline
