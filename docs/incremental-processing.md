# Incremental Processing & Idempotency

## 1. Incremental Ingestion Strategy

Full-table scans and blind re-processing of historical data degrade database performance and increase pipeline execution latency. The pipeline implements a **High-Watermark Ingestion Strategy**.

### How Watermarking Works:
1. **Extraction Step**: `RelationalDbExtractor` queries the `WatermarkManager` for the latest recorded watermark timestamp for the source (e.g. `2026-01-17 16:20:00+00:00`).
2. **Filtering Query**:
   ```sql
   SELECT * FROM legacy_orders
   WHERE last_modified_at > :watermark
   ORDER BY last_modified_at ASC;
   ```
3. **High-Watermark Computation**: During extraction, the maximum `last_modified_at` in the ingested batch is captured.
4. **Atomic Watermark Persistence**: Upon verified load into PostgreSQL, `WatermarkManager` updates `data/metadata/watermarks.json` and records the watermark in `pipeline_runs.watermark_timestamp`.
5. **Subsequent Run**: The next pipeline run fetches only newly inserted or modified records (`0 records fetched` if no new updates exist).

---

## 2. Idempotency Guarantees

Idempotency guarantees that executing the pipeline multiple times over identical or overlapping input data produces the exact same final state in PostgreSQL without duplicate records.

### Strategy:
1. **Natural Compound Key**: Every record has a composite key `(source_system, source_record_id)` with a unique constraint in PostgreSQL:
   ```sql
   CONSTRAINT uq_sales_source_record UNIQUE (source_system, source_record_id)
   ```
2. **PostgreSQL Batch Upsert**:
   ```sql
   INSERT INTO sales (sale_id, customer_id, product_id, quantity, unit_price, total_amount, sale_date, payment_method, source_system, source_record_id, updated_at)
   VALUES (:sale_id, :customer_id, :product_id, :quantity, :unit_price, :total_amount, :sale_date, :payment_method, :source_system, :source_record_id, :updated_at)
   ON CONFLICT (source_system, source_record_id)
   DO UPDATE SET
       customer_id = EXCLUDED.customer_id,
       product_id = EXCLUDED.product_id,
       quantity = EXCLUDED.quantity,
       unit_price = EXCLUDED.unit_price,
       total_amount = EXCLUDED.total_amount,
       sale_date = EXCLUDED.sale_date,
       payment_method = EXCLUDED.payment_method,
       updated_at = EXCLUDED.updated_at;
   ```
3. **Dimension Pre-Loading**: `customers` and `products` dimensions are upserted before the sales fact table to prevent foreign key violations.
