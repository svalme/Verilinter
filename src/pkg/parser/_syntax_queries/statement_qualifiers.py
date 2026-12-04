"""The `unique`, `priority` and `unique0` qualifier of an `if` or a `case` statement, read from the statement."""
from __future__ import annotations

from .node_kind_checks import is_case_statement, is_conditional_statement


def _normalized_unique_or_priority(raw: object) -> str | None:
    value = getattr(raw, "uniqueOrPriority", None)
    if value is None:
        return None
    normalized = str(value).strip()
    return normalized or None


def case_statement_unique_or_priority(raw: object) -> str | None:
    if not is_case_statement(raw):
        return None
    return _normalized_unique_or_priority(raw)


def conditional_statement_unique_or_priority(raw: object) -> str | None:
    if not is_conditional_statement(raw):
        return None
    return _normalized_unique_or_priority(raw)
