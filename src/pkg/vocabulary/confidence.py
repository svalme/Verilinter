"""How sure the tool is that a finding is right."""
from __future__ import annotations

from enum import StrEnum


class Confidence(StrEnum):
    """The values are the strings findings and the store have always held. This is how sure one finding is; what a rule
    asserts about the code is its claim, a different vocabulary that shares the word `analysis_limit`."""

    DEFINITE = "definite"  # the finding is certain
    HEURISTIC = "heuristic"  # the finding rests on a pattern that is usually right
    ANALYSIS_LIMIT = "analysis_limit"  # the tool could not decide and says so
    UNREVIEWED = "unreviewed"  # not yet classified
