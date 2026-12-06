"""Optional filter selecting which lint rules run by code, category, or profile."""
from __future__ import annotations

from dataclasses import dataclass

from .category import RuleCategory
from .profile import RuleProfile


@dataclass(frozen=True)
class RuleSelection:
    """Optional runner-side filter for rule metadata.

    This is intentionally lightweight and default-open: omitted filters do not
    constrain the rule set, and untagged rules stay enabled under profile
    filtering so profile support can roll out incrementally.
    """

    enabled_codes: frozenset[str] | None = None
    enabled_categories: frozenset[RuleCategory] | None = None
    enabled_profiles: frozenset[RuleProfile] | None = None
