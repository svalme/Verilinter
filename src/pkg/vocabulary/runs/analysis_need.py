"""What a run asks the analysis to record, beyond what the enabled rules need."""
from __future__ import annotations

from enum import StrEnum


class AnalysisNeed(StrEnum):
    """A record or judgment that a caller (a report) needs and no enabled rule declares."""

    ANALYSIS_LIMITS = "analysis_limits"  # the limits report: written from the judgments of the whole set, so the set is walked for it
