"""Base quality check interfaces and validation result structures."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Set
import pandas as pd


@dataclass
class ValidationResult:
    """Detailed outcome from a single rule evaluation."""

    check_name: str
    source: str
    status: str  # PASS, WARNING, FAIL
    severity: str  # INFO, WARNING, ERROR, CRITICAL
    records_checked: int
    records_failed: int
    failed_indices: Set[int] = field(default_factory=set)
    failure_reason: str = ""

    @property
    def failure_rate(self) -> float:
        """Calculate proportion of failed records."""
        if self.records_checked == 0:
            return 0.0
        return round(self.records_failed / self.records_checked, 4)


class BaseQualityCheck(ABC):
    """Abstract interface for all data-quality check rules."""

    def __init__(self, name: str, severity: str = "ERROR"):
        self.name = name
        self.severity = severity

    @abstractmethod
    def evaluate(self, df: pd.DataFrame, source: str = "UNKNOWN") -> ValidationResult:
        """Evaluate rule against DataFrame and return ValidationResult with failed row indices."""
        raise NotImplementedError
