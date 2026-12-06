"""How serious a finding is reported to be."""
from __future__ import annotations

from enum import StrEnum


class Severity(StrEnum):
    """The values are the strings findings, configuration and the store have always held."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"
