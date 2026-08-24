"""Unit tests for structured logging and secret masking."""

import json
import logging
from etl.utils.logging import redact_sensitive_data, StructuredJsonFormatter


class TestLoggingRedaction:
    """Tests that sensitive credentials are never leaked in logs."""

    def test_redact_connection_string_password(self):
        raw = "Connecting to postgresql://user:supersecretpass123@localhost:5432/mydb"
        redacted = redact_sensitive_data(raw)
        assert "supersecretpass123" not in redacted
        assert "********" in redacted

    def test_redact_token_and_apikey(self):
        raw = "API call with token: secret_api_key_9999 and password='my_password'"
        redacted = redact_sensitive_data(raw)
        assert "secret_api_key_9999" not in redacted
        assert "my_password" not in redacted


class TestStructuredJsonFormatter:
    """Tests JSON log formatting output."""

    def test_json_formatter_produces_valid_json(self):
        formatter = StructuredJsonFormatter()
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname=__file__,
            lineno=10,
            msg="Extraction completed",
            args=(),
            exc_info=None,
        )
        record.pipeline_run_id = "RUN-123"
        record.stage = "extract"
        record.records_processed = 42

        formatted = formatter.format(record)
        data = json.loads(formatted)

        assert data["level"] == "INFO"
        assert data["message"] == "Extraction completed"
        assert data["pipeline_run_id"] == "RUN-123"
        assert data["stage"] == "extract"
        assert data["records_processed"] == 42
        assert "timestamp" in data
