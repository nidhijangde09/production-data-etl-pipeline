"""Command-Line Interface for the Production Data ETL Pipeline."""

import json
import sys
from typing import List, Optional
import click
from sqlalchemy import text
from etl.config.settings import get_settings
from etl.config.database import get_db_manager
from etl.pipelines.orchestrator import MasterETLPipeline
from etl.pipelines.watermark import WatermarkManager
from etl.utils.logging import configure_logging, get_logger

logger = get_logger(__name__)


@click.group()
@click.option("--log-level", default="INFO", help="Logging level (DEBUG, INFO, WARNING, ERROR)")
@click.option("--log-format", default="text", type=click.Choice(["json", "text"]), help="Log output format")
def cli(log_level: str, log_format: str) -> None:
    """Production Data ETL Pipeline CLI."""
    configure_logging(level=log_level, log_format=log_format)


@cli.command("run")
@click.option(
    "--source",
    "-s",
    multiple=True,
    type=click.Choice(["csv", "api", "db", "all"], case_sensitive=False),
    help="Target source(s) to extract. Defaults to all.",
)
@click.option("--full-refresh", is_flag=True, default=False, help="Reset watermarks and reprocess all data from scratch.")
@click.option("--dry-run", is_flag=True, default=False, help="Extract, transform, and validate without writing to DB.")
def run_pipeline(source: tuple[str, ...], full_refresh: bool, dry_run: bool) -> None:
    """Execute the end-to-end multi-source ETL pipeline."""
    selected_sources = None
    if source and "all" not in [s.lower() for s in source]:
        selected_sources = list(source)

    pipeline = MasterETLPipeline()
    summary = pipeline.run(
        sources=selected_sources,
        full_refresh=full_refresh,
        dry_run=dry_run,
    )

    click.echo("\n" + "=" * 60)
    click.echo("             PIPELINE EXECUTION SUMMARY")
    click.echo("=" * 60)
    click.echo(f"Run ID:            {summary.run_id}")
    click.echo(f"Status:            {summary.status}")
    click.echo(f"Duration:          {summary.duration_seconds}s")
    click.echo(f"Records Extracted: {summary.records_extracted}")
    click.echo(f"Records Valid:     {summary.records_valid}")
    click.echo(f"Records Quarantined:{summary.records_rejected}")
    click.echo(f"Records Loaded:    {summary.records_loaded}")
    if summary.error_message:
        click.echo(f"Error:             {summary.error_message}")
    click.echo("=" * 60)

    if summary.quality_checks:
        click.echo("\nData Quality Rule Summary:")
        for check in summary.quality_checks:
            tag = "PASS" if check.status == "PASS" else "FAIL"
            click.echo(f"  [{tag:<4}] {check.source:<12} {check.check_name:<40} ({check.records_failed}/{check.records_checked} failed)")
    click.echo("")

    if summary.status == "FAILED":
        sys.exit(1)


@cli.command("status")
@click.option("--limit", default=5, help="Number of recent runs to display")
def pipeline_status(limit: int) -> None:
    """View recent pipeline execution history and watermark state."""
    db_mgr = get_db_manager()
    settings = get_settings()
    watermark_mgr = WatermarkManager(settings.WATERMARK_STORAGE_DIR)

    click.echo("\n--- Current Watermark State ---")
    watermarks = watermark_mgr.get_all_watermarks()
    if watermarks:
        for src, val in watermarks.items():
            click.echo(f"  {src:<20}: {val}")
    else:
        click.echo("  No watermarks stored (clean slate).")

    click.echo(f"\n--- Last {limit} Pipeline Runs in Data Warehouse ---")
    try:
        with db_mgr.engine.connect() as conn:
            rows = conn.execute(text(f"""
                SELECT run_id, pipeline_name, status, start_time, duration_seconds,
                       records_extracted, records_valid, records_rejected, records_loaded
                FROM pipeline_runs
                ORDER BY start_time DESC
                LIMIT :limit
            """), {"limit": limit}).fetchall()

            if not rows:
                click.echo("  No pipeline runs found in database.")
                return

            click.echo(f"{'Run ID':<32} {'Status':<15} {'Extracted':<10} {'Valid':<8} {'Quarantine':<12} {'Loaded':<8}")
            click.echo("-" * 90)
            for row in rows:
                click.echo(
                    f"{row[0]:<32} {row[2]:<15} {row[5]:<10} {row[6]:<8} {row[7]:<12} {row[8]:<8}"
                )
    except Exception as exc:
        click.echo(f"Could not query database for runs: {exc}")


@cli.command("quarantine")
@click.option("--limit", default=10, help="Number of quarantined records to show")
def inspect_quarantine(limit: int) -> None:
    """Display recent quarantined records with their rejection reasons."""
    db_mgr = get_db_manager()
    click.echo(f"\n--- Quarantined Records (Limit: {limit}) ---")
    try:
        with db_mgr.engine.connect() as conn:
            rows = conn.execute(text(f"""
                SELECT quarantine_id, source_system, source_record_id, rejection_reasons, created_at
                FROM quarantined_records
                ORDER BY created_at DESC
                LIMIT :limit
            """), {"limit": limit}).fetchall()

            if not rows:
                click.echo("  Quarantine is empty! No rejected records found.")
                return

            for row in rows:
                click.echo(f"\nID:       {row[0]}")
                click.echo(f"Source:   {row[1]} (Record ID: {row[2]})")
                click.echo(f"Reasons:  {row[3]}")
                click.echo(f"Time:     {row[4]}")
    except Exception as exc:
        click.echo(f"Could not query quarantine records: {exc}")


@cli.command("seed")
def seed_data() -> None:
    """Seed synthetic sample datasets (CSV and legacy source DB)."""
    from etl.utils.seeder import seed_all
    seed_all()
    click.echo("Successfully generated synthetic sample datasets for CSV and Source DB.")


def main() -> None:
    """Main entrypoint for CLI execution."""
    cli()


if __name__ == "__main__":
    main()
