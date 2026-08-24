# Data Quality & Validation Framework

## 1. Overview

Data quality is the foundational gatekeeper of the pipeline. Bad records (missing foreign keys, unparseable timestamps, negative pricing, unsupported categorical values) are intercepted and quarantined prior to loading into the target database.

## 2. Declarative Rule Catalog

| Rule Class | Checked Columns | Condition | Action on Failure |
|---|---|---|---|
| `NullValueCheck` | `customer_id`, `product_id`, `quantity`, `unit_price`, `sale_date` | `val is not None and val != ""` | Quarantine row with missing field description |
| `DuplicateCheck` | `source_system`, `source_record_id` | Unique natural key | Quarantine subsequent duplicate rows |
| `NumericRangeCheck` | `quantity` | `quantity > 0` | Quarantine row |
| `NumericRangeCheck` | `unit_price`, `total_amount` | `unit_price >= 0`, `total >= 0` | Quarantine row |
| `ValidDateCheck` | `sale_date` | `sale_date <= NOW() + 1 day` and `sale_date >= 2000-01-01` | Quarantine row |
| `CategoricalMembershipCheck` | `payment_method` | In `{'CREDIT_CARD', 'DEBIT_CARD', 'PAYPAL', 'APPLE_PAY', 'GOOGLE_PAY', 'BANK_TRANSFER', 'CASH'}` | Quarantine row |

## 3. Quarantine Strategy

When `DataQualityEngine.validate(df, source_name)` executes:
1. Every rule evaluates against the DataFrame and identifies indices of failing rows.
2. Failing indices across all rules are gathered into a composite rejection set.
3. Specific human-readable error messages from each failing check are attached to the row's `rejection_reasons` array.
4. The DataFrame is partitioned:
   - `df_valid`: rows that passed 100% of checks -> sent to `PostgresLoader.load_sales()`
   - `df_rejected`: rows that failed >=1 check -> sent to `PostgresLoader.load_quarantined_records()` and written to `data/quarantine/quarantined_<run_id>.json`.

## 4. Querying Quality Metrics

Quality check results are stored in PostgreSQL table `data_quality_results`:
```sql
SELECT check_name, source, status, records_checked, records_failed, failure_rate, failure_reason
FROM data_quality_results
WHERE run_id = 'RUN-20260824125341-3daf8b'
ORDER BY failure_rate DESC;
```
