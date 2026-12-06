from __future__ import annotations

from ..vocabulary.findings.profile import RuleProfile
from ..vocabulary.findings.rule_selection import RuleSelection


def available_rule_profiles() -> tuple[RuleProfile, ...]:
    """Return the stable set of built-in internal rule-profile names."""

    return tuple(RuleProfile)


def parse_rule_profile(name: str) -> RuleProfile:
    """The profile `name` spells. A name that is not a profile raises, with the valid names."""

    try:
        return RuleProfile(name)
    except ValueError:
        available = ", ".join(available_rule_profiles())
        raise ValueError(f"unknown rule profile '{name}'; available profiles: {available}") from None


def rule_selection_for_profile(name: str) -> RuleSelection:
    """Return the built-in RuleSelection for `name`.

    This is intentionally an internal convenience layer for code/tests. The CLI
    still does not expose profile selection yet.
    """

    profile = parse_rule_profile(name)
    if profile is RuleProfile.ALL:
        return RuleSelection()
    return RuleSelection(enabled_profiles=frozenset({profile}))
