"""The parts of a case statement: its items, the expressions and the clause of an item, and whether there is a default item.

Pure syntax: nothing here evaluates an expression or looks at a scope.
"""
from __future__ import annotations

from ..node_access import kind_of
from ...vocabulary.expressions.case_style import CaseStyle
from ..syntax_kinds import (
    CASEX_KEYWORD_TOKEN_KIND,
    CASEZ_KEYWORD_TOKEN_KIND,
    INSIDE_KEYWORD_TOKEN_KIND,
    MATCHES_KEYWORD_TOKEN_KIND,
    VALUE_RANGE_EXPRESSION_KIND,
)
from ..types import DefaultCaseItemNode, SyntaxNode


def case_statement_items(raw: object) -> list[SyntaxNode]:
    """Return the case-item nodes under a `CaseStatementSyntax`, or `[]` if the
    node has no recognizable item list."""
    items = getattr(raw, "items", None)
    if items is None:
        return []
    return [item for item in items if isinstance(item, SyntaxNode)]


def case_item_expressions(raw: object) -> list[SyntaxNode]:
    """Return the selector expressions for one case item, or `[]` when the item
    has no expression list (for example a `default` item)."""
    items = getattr(raw, "expressions", None)
    if items is None:
        return []
    return [item for item in items if isinstance(item, SyntaxNode)]


def case_generate_keyword_token(raw: object) -> object | None:
    """The `case` keyword token of a generate `case`, None for any other node."""
    return getattr(raw, "keyword", None)


def case_item_range_bounds(raw: object) -> tuple[SyntaxNode, SyntaxNode] | None:
    """The low and high bound expressions of a range item (`[a:b]` of a `case ... inside`), or None for any other item expression."""
    if kind_of(raw) != VALUE_RANGE_EXPRESSION_KIND:
        return None
    low, high = getattr(raw, "left", None), getattr(raw, "right", None)
    return (low, high) if isinstance(low, SyntaxNode) and isinstance(high, SyntaxNode) else None


def case_statement_style(raw: object) -> CaseStyle | None:
    """How a case statement compares an item with the selector, or None for a `case ... matches` statement (its items are
    patterns)."""
    modifier = kind_of(getattr(raw, "matchesOrInside", None))
    if modifier == MATCHES_KEYWORD_TOKEN_KIND:
        return None
    if modifier == INSIDE_KEYWORD_TOKEN_KIND:
        return CaseStyle.INSIDE
    keyword = kind_of(getattr(raw, "caseKeyword", None))
    if keyword == CASEX_KEYWORD_TOKEN_KIND:
        return CaseStyle.CASEX
    return CaseStyle.CASEZ if keyword == CASEZ_KEYWORD_TOKEN_KIND else CaseStyle.CASE


def case_item_clause(raw: object) -> SyntaxNode | None:
    """Return the statement or clause body under a case item, or None."""
    clause = getattr(raw, "clause", None)
    return clause if isinstance(clause, SyntaxNode) else None


def has_default_case_item(raw: object) -> bool:
    items = getattr(raw, "items", [])
    return any(isinstance(item, DefaultCaseItemNode) for item in items)
