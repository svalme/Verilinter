"""What a rule says about the code it reports."""
from __future__ import annotations

from enum import StrEnum


class Claim(StrEnum):
    """What a finding asserts. The values are the strings the rules, `docs/RULES.md` and the run scripts have always held.
    This is the rule's claim; how sure one finding is, is its `Confidence`, a different vocabulary that shares the word
    `analysis_limit`."""

    DEFECT = "defect"  # the language rules the code out, or it cannot work
    RISK = "risk"  # legal code that can go wrong and that the code does not show to be safe
    CONVENTION = "convention"  # a project choice that claims no behavior
    ANALYSIS_LIMIT = "analysis_limit"  # the tool could not decide, and says so; asserts nothing about the code
