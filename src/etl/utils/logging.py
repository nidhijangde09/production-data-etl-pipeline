"""Structured logging engine supporting JSON and formatted text with secret redaction."""

import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional

# Regex patterns to redact sensitive credentials from log strings
SENSITIVE_PATTERNS = [
    re.compile(r'(?i)(password|secret|token|apikey|api_key|auth|bearer)\s*[:=]\s*([\'"][^\'"]+[\'"]|[^\s,]+)'),
    re.compile(r'(?i)(postgresql|postgres|mysql|sqlite)://[^:]+:([^@]+)@'),
]


def redact_sensitive_data(message: str) -> str:
    """Mask credentials, passwords, and tokens in log strings."""
    if not isinstance(message, str):
        return message
    sanitized = message
    # Mask connection URI passwords
    sanitized = re.sub(
        r'(://[^:]+:)([^@]+)(@)',
        r'\1********\3',
        sanitized,
    )
    # Mask password / secret assignments
    for pattern in SENSITIVE_PATTERNS:
        sanitized = pattern.sub(r'\1=********', sanitized)
    return sanitized


class StructuredJsonFormatter(logging.Formatter):
    """Custom logging formatter that emits JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_sensitive_data(record.getMessage()),
        }

        # Include structured context variables if present
        for attr in ["pipeline_run_id", "stage", "source", "records_processed", "duration_ms"]:
            val = getattr(record, attr, None)
            if val is not None:
                log_obj[attr] = val

        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_obj)


class ConsoleFormatter(logging.Formatter):
    """Clean, human-readable console formatter for CLI mode."""

    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        run_id = getattr(record, "pipeline_run_id", "-")
        stage = getattr(record, "stage", "-")
        msg = redact_sensitive_data(record.getMessage())
        return f"[{timestamp}] [{record.levelname:<5}] [{stage:<10}] {msg} (run: {run_id})"


class StructuredLogger(logging.LoggerAdapter):
    """Logger adapter to attach structured execution context."""

    def __init__(self, logger: logging.Logger, extra: Optional[Dict[str, Any]] = None):
        super().__init__(logger, extra or {})

    def process(self, msg: Any, kwargs: Any) -> tuple[Any, Any]:
        extra = dict(self.extra)
        if "extra" in kwargs:
            extra.update(kwargs["extra"])
        kwargs["extra"] = extra
        return msg, kwargs


def configure_logging(level: str = "INFO", log_format: str = "json") -> None:
    """Configure root logging handler with structured JSON or text formatting."""
    root_logger = logging.getLogger()
    root_logger.setLevel(level.upper())

    # Clear existing handlers
    while root_logger.handlers:
        root_logger.removeHandler(root_logger.handlers[0])

    handler = logging.StreamHandler(sys.stdout)
    if log_format.lower() == "json":
        handler.setFormatter(StructuredJsonFormatter())
    else:
        handler.setFormatter(ConsoleFormatter())

    root_logger.addHandler(handler)


def get_logger(name: str, pipeline_run_id: str = "-", stage: str = "-") -> StructuredLogger:
    """Obtain a structured logger with context attributes."""
    base_logger = logging.getLogger(name)
    return StructuredLogger(
        base_logger,
        extra={"pipeline_run_id": pipeline_run_id, "stage": stage},
    )
