"""The topic group a rule belongs to."""
from __future__ import annotations

from enum import StrEnum


class RuleCategory(StrEnum):
    """The values are the strings findings, the store and the configuration have always carried. `--category` and the
    `categories` configuration field select rules by these names."""

    RTL_CORRECTNESS = "rtl_correctness"
    SV_SUBSET = "sv_subset"
    CLASSIC_RTL_EXCLUSION = "classic_rtl_exclusion"
    SEMANTIC_CORRECTNESS = "semantic_correctness"
    RTL_SUBSET = "rtl_subset"
    MODULE_CORRECTNESS = "module_correctness"
    RTL_STYLE = "rtl_style"
    MODULE_STYLE = "module_style"
    DECLARATIONS_AND_TYPES = "declarations_and_types"
    ANALYSIS_LIMITS = "analysis_limits"
    SYNTAX_AND_STRUCTURE = "syntax_and_structure"  # a finding of the parser or the elaboration, not of a rule
    UNCATEGORIZED = "uncategorized"  # a rule that sets no category
