"""The `unique`, `priority` and `unique0` qualifier of an `if` or a `case` statement, read from the statement."""
from __future__ import annotations

from enum import StrEnum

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
from ..node_access import kind_of


class StatementQualifier(StrEnum):
    """The qualifier written before `if` or `case`. The values are the keywords, so a qualifier equals its text."""

    UNIQUE = "unique"
    PRIORITY = "priority"
    UNIQUE0 = "unique0"


# slang may not name the `unique0` token in an older release, and no token then carries it
_UNIQUE0_TOKEN_KINDS = () if UNIQUE0_TOKEN_KIND is None else (UNIQUE0_TOKEN_KIND,)


def _qualifier_of(raw: object) -> StatementQualifier | None:
    value = getattr(raw, "uniqueOrPriority", None)
    if value is None:
        return None
    try:
        return StatementQualifier(str(value).strip())
    except ValueError:
        return None


def case_statement_unique_or_priority(raw: object) -> StatementQualifier | None:
    if not is_case_statement(raw):
        return None
    return _qualifier_of(raw)


def conditional_statement_unique_or_priority(raw: object) -> StatementQualifier | None:
    if not is_conditional_statement(raw):
        return None
    return _qualifier_of(raw)


def _is_qualifier_token(raw: object, ctx: "Context", token_kinds: tuple, enclosing, qualifier_of, accepted: frozenset) -> bool:
    """True when `raw` is one of `token_kinds` and the statement `enclosing(ctx)` finds is written with one of `accepted`."""
    if kind_of(raw) not in token_kinds:
        return False
    statement = enclosing(ctx)
    if statement is None:
        return False
    return qualifier_of(statement.raw) in accepted


def is_unique_if_token(raw: object, ctx: "Context") -> bool:
    return _is_qualifier_token(
        raw, ctx, (UNIQUE_KEYWORD_TOKEN_KIND,), enclosing_conditional_statement,
        conditional_statement_unique_or_priority, frozenset({StatementQualifier.UNIQUE}),
    )


def is_priority_if_token(raw: object, ctx: "Context") -> bool:
    return _is_qualifier_token(
        raw, ctx, (PRIORITY_KEYWORD_TOKEN_KIND,), enclosing_conditional_statement,
        conditional_statement_unique_or_priority, frozenset({StatementQualifier.PRIORITY}),
    )


def is_unique0_if_token(raw: object, ctx: "Context") -> bool:
    return _is_qualifier_token(
        raw, ctx, _UNIQUE0_TOKEN_KINDS, enclosing_conditional_statement,
        conditional_statement_unique_or_priority, frozenset({StatementQualifier.UNIQUE0}),
    )


def is_unique_priority_case_token(raw: object, ctx: "Context") -> bool:
    return _is_qualifier_token(
        raw, ctx, tuple(UNIQUE_PRIORITY_TOKEN_KINDS), enclosing_case_statement,
        case_statement_unique_or_priority, frozenset({StatementQualifier.UNIQUE, StatementQualifier.PRIORITY}),
    )


def is_unique0_case_token(raw: object, ctx: "Context") -> bool:
    return _is_qualifier_token(
        raw, ctx, _UNIQUE0_TOKEN_KINDS, enclosing_case_statement,
        case_statement_unique_or_priority, frozenset({StatementQualifier.UNIQUE0}),
    )
