"""Unit tests for Command Line Interface (CLI) commands using Click CliRunner."""

from pathlib import Path
from click.testing import CliRunner
from sqlalchemy import create_engine, text
from etl.cli import cli
from etl.config.database import Base


class TestCLI:
    """CLI testing suite covering all commands and options."""

    def test_cli_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "Production Data ETL Pipeline CLI" in result.output

    def test_cli_run_dry_run(self, tmp_path: Path):
        runner = CliRunner()
        result = runner.invoke(cli, ["run", "--dry-run", "--source", "csv"])
        assert result.exit_code == 0
        assert "PIPELINE EXECUTION SUMMARY" in result.output
        assert "DryRun: True" in result.output

    def test_cli_status_command(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["status", "--limit", "3"])
        assert result.exit_code == 0
        assert "Current Watermark State" in result.output

    def test_cli_quarantine_command(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["quarantine", "--limit", "3"])
        assert result.exit_code == 0
        assert "Quarantined Records" in result.output

    def test_cli_seed_command(self, tmp_path: Path):
        runner = CliRunner()
        result = runner.invoke(cli, ["seed"])
        assert result.exit_code == 0
        assert "Successfully generated synthetic sample datasets" in result.output
