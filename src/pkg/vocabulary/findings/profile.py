"""The built-in rule profiles."""
from __future__ import annotations

from enum import StrEnum


class RuleProfile(StrEnum):
    """The values are the names `--profile` and the `profile` configuration field accept. A rule lists the profiles it
    belongs to; selecting a profile keeps the rules that list it. `ALL` is a choice of the user that keeps every rule:
    no rule lists it, and it never reaches a rule selection."""

    ALL = "all"
    RTL_STRICT = "rtl_strict"
    SV_RTL_SUBSET = "sv_rtl_subset"
    LEGACY_VERILOG = "legacy_verilog"
