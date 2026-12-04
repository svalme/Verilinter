"""The `unique`, `priority` and `unique0` qualifier of an `if` or a `case` statement, read from the statement."""
from __future__ import annotations

from .node_kind_checks import is_case_statement, is_conditional_statement
from .enclosing_constructs import (
    enclosing_conditional_statement,
    enclosing_case_statement,
)
from ..syntax_kinds import (
    PRIORITY_KEYWORD_TOKEN_KIND,
    UNIQUE0_TOKEN_KIND,
    UNIQUE_KEYWORD_TOKEN_KIND,
    UNIQUE_PRIORITY_TOKEN_KINDS,
)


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


def is_unique_if_token(raw: object, ctx: "Context") -> bool:
    if getattr(raw, "kind", None) != UNIQUE_KEYWORD_TOKEN_KIND:
        return False

    conditional_statement = enclosing_conditional_statement(ctx)
    if conditional_statement is None:
        return False

    return conditional_statement_unique_or_priority(conditional_statement.raw) == "unique"


def is_priority_if_token(raw: object, ctx: "Context") -> bool:
    if getattr(raw, "kind", None) != PRIORITY_KEYWORD_TOKEN_KIND:
        return False

    conditional_statement = enclosing_conditional_statement(ctx)
    if conditional_statement is None:
        return False

    return conditional_statement_unique_or_priority(conditional_statement.raw) == "priority"


def is_unique0_if_token(raw: object, ctx: "Context") -> bool:
    if UNIQUE0_TOKEN_KIND is None or getattr(raw, "kind", None) != UNIQUE0_TOKEN_KIND:
        return False

    conditional_statement = enclosing_conditional_statement(ctx)
    if conditional_statement is None:
        return False

    return conditional_statement_unique_or_priority(conditional_statement.raw) == "unique0"


def is_unique_priority_case_token(raw: object, ctx: "Context") -> bool:
    if getattr(raw, "kind", None) not in UNIQUE_PRIORITY_TOKEN_KINDS:
        return False

    case_statement = enclosing_case_statement(ctx)
    if case_statement is None:
        return False

    return case_statement_unique_or_priority(case_statement.raw) in {"unique", "priority"}


def is_unique0_case_token(raw: object, ctx: "Context") -> bool:
    if UNIQUE0_TOKEN_KIND is None or getattr(raw, "kind", None) != UNIQUE0_TOKEN_KIND:
        return False

    case_statement = enclosing_case_statement(ctx)
    if case_statement is None:
        return False

    return case_statement_unique_or_priority(case_statement.raw) == "unique0"
