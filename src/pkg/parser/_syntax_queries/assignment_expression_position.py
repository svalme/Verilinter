"""Where an assignment written as an expression sits, and what the language says about that position.

An assignment can be used as an expression only in procedural code and only inside parentheses (`if ((a = b))`).
Without the parentheses (`if (a = b)`, `x = a = b`) or outside procedural code (a continuous assign, a parameter
value, a generate condition) the language rejects it. The answer is read from the syntax alone."""
from __future__ import annotations

from ..syntax_kinds import (
    FUNCTION_DECLARATION_KIND,
    MODULE_DECLARATION_KIND,
    PARENTHESIZED_EXPRESSION_KIND,
    PROCEDURAL_BLOCK_KINDS,
    TASK_DECLARATION_KIND,
)
from ..types import SyntaxNode
from ..visited_once import VisitedOnce

_PROCEDURAL_KINDS = {*PROCEDURAL_BLOCK_KINDS, FUNCTION_DECLARATION_KIND, TASK_DECLARATION_KIND}


def is_parenthesized_assignment(raw: object) -> bool:
    """True when the assignment expression is the direct content of a pair of parentheses."""
    return getattr(getattr(raw, "parent", None), "kind", None) == PARENTHESIZED_EXPRESSION_KIND


def is_in_procedural_code(raw: object) -> bool:
    """True when the node sits inside a procedural block (`initial`, `always*`, `final`), a function or a task."""
    node = getattr(raw, "parent", None)
    seen = VisitedOnce()
    while isinstance(node, SyntaxNode) and seen.first_time(node):
        kind = getattr(node, "kind", None)
        if kind in _PROCEDURAL_KINDS:
            return True
        if kind == MODULE_DECLARATION_KIND:
            return False
        node = getattr(node, "parent", None)
    return False


def assignment_expression_is_rejected(raw: object) -> bool:
    """True when the language rejects this assignment used as an expression: it is not parenthesized, or it is not
    in procedural code."""
    return not is_parenthesized_assignment(raw) or not is_in_procedural_code(raw)
