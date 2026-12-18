"""Rule-layer matching predicate for `RuleSelection` metadata filters."""
from __future__ import annotations

from ..vocabulary.findings.rule_selection import RuleSelection
from .base_diagnostic import BaseDiagnostic


def allows_rule(selection: RuleSelection | None, rule: BaseDiagnostic) -> bool:
    """Return True when `selection` enables `rule` based on its code, category, and default profiles. No selection (None)
    enables every rule that is not opt-in; an opt-in rule runs only when the selection names its code."""
    if rule.opt_in and (selection is None or selection.enabled_codes is None or rule.code not in selection.enabled_codes):
        return False
    if selection is None:
        return True
    if selection.enabled_codes is not None and rule.code not in selection.enabled_codes:
        return False

    if selection.enabled_categories is not None and rule.category not in selection.enabled_categories:
        return False

    if selection.enabled_profiles is None:
        return True

    if not rule.default_profiles:
        return True

    return not selection.enabled_profiles.isdisjoint(rule.default_profiles)
