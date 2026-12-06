"""A `unique if` or `priority if` chain that has no final `else`.

The standard says a violation report is issued when no condition of a `unique if` or `priority if` matches, unless
there is an explicit `else`. So a chain marked `unique` or `priority` with no final `else` can report a violation at
run time, and adding an `else` settles it. A `unique0 if` reports no violation when none matches, so it is not
covered. The answer is read from the syntax alone."""
from __future__ import annotations

from ..syntax_kinds import CONDITIONAL_STATEMENT_KIND
from ..types import SyntaxNode
from ..traversal.visited_once import VisitedOnce
from .statement_qualifiers import StatementQualifier, conditional_statement_unique_or_priority
from ..node_access import kind_of


def unique_priority_if_without_else(raw: object) -> bool:
    """True for the first `if` of a chain that is marked `unique` or `priority` and ends without an `else`."""
    if kind_of(raw) != CONDITIONAL_STATEMENT_KIND:
        return False
    if conditional_statement_unique_or_priority(raw) not in (StatementQualifier.UNIQUE, StatementQualifier.PRIORITY):
        return False
    node = raw
    seen = VisitedOnce()
    while isinstance(node, SyntaxNode) and seen.first_time(node):
        else_clause = getattr(node, "elseClause", None)
        if else_clause is None:
            return True
        following = getattr(else_clause, "clause", None)
        if kind_of(following) != CONDITIONAL_STATEMENT_KIND:
            return False  # a plain `else` ends the chain
        node = following
    return False
