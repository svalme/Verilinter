"""The parts of a case statement: its items, the expressions and the clause of an item, and whether there is a default item.

Pure syntax: nothing here evaluates an expression or looks at a scope.
"""
from __future__ import annotations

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


def case_item_clause(raw: object) -> SyntaxNode | None:
    """Return the statement or clause body under a case item, or None."""
    clause = getattr(raw, "clause", None)
    return clause if isinstance(clause, SyntaxNode) else None


def has_default_case_item(raw: object) -> bool:
    items = getattr(raw, "items", [])
    return any(isinstance(item, DefaultCaseItemNode) for item in items)
