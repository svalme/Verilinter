"""Rule-layer matching predicate for `RuleSelection` metadata filters."""
from __future__ import annotations

from ..vocabulary.findings.rule_selection import RuleSelection
from .base_diagnostic import BaseDiagnostic


def allows_rule(selection: RuleSelection, rule: BaseDiagnostic) -> bool:
    """Return True when `selection` enables `rule` based on its code, category, and default profiles."""
    if selection.enabled_codes is not None and rule.code not in selection.enabled_codes:
        return False

    if selection.enabled_categories is not None and rule.category not in selection.enabled_categories:
        return False

    if selection.enabled_profiles is None:
        return True

    if not rule.default_profiles:
        return True

    return not selection.enabled_profiles.isdisjoint(rule.default_profiles)
