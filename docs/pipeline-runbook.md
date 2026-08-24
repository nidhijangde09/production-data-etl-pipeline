# Pipeline Operations Runbook

## 1. Quick Reference Commands

| Task | Command |
|---|---|
| Run Complete Pipeline | `python -m etl run` |
| Dry Run (Test without writing to DB) | `python -m etl run --dry-run` |
| Ingest Only CSV Source | `python -m etl run --source csv` |
| Ingest Only REST API Source | `python -m etl run --source api` |
| Ingest Only Relational DB Source | `python -m etl run --source db` |
| Full Historical Re-Sync | `python -m etl run --full-refresh` |
| Check Pipeline Status & Watermarks | `python -m etl status` |
| Inspect Quarantined Records | `python -m etl quarantine --limit 10` |
| Seed Synthetic Demo Data | `python -m etl seed` |
| Run Test Suite & Coverage | `pytest --cov=src/etl --cov-report=term-missing` |

---

## 2. Failure Scenarios and Remediation

### Scenario A: REST API 503 / Timeout Failure
- **Symptoms**: Log records `REST API Extraction failed: 503 Server Error`.
- **Pipeline Behavior**: The pipeline catches the error, marks REST API as failed, but continues extracting CSV and Relational DB. Status ends in `PARTIAL_SUCCESS`.
- **Resolution**: Check API endpoint health; the next run will pick up from the last recorded watermark.

### Scenario B: Quarantined Records Spike
- **Symptoms**: `Records Quarantined` in summary is elevated.
- **Diagnostic**: Run `python -m etl quarantine --limit 20` to view reasons.
- **Remediation**: Check upstream source formats. If an upstream payment method was newly introduced, update `ALLOWED_PAYMENT_METHODS` in `quality_engine.py`.

### Scenario C: Database Connection Loss During Load
- **Symptoms**: `PostgreSQL batch load failed, transaction rolled back`.
- **Pipeline Behavior**: Entire batch transaction rolls back cleanly; no partial or corrupt state remains. Watermark is NOT advanced.
- **Remediation**: Verify PostgreSQL container / server status and retry `python -m etl run`.
