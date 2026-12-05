"""Where an assignment written as an expression sits, and what the language says about that position.

An assignment can be used as an expression only in procedural code, only inside parentheses (`if ((a = b))`), and
without a timing control (`a = #1 b`). The standard also makes it illegal in an event expression and in an expression
within a procedural continuous assignment (`assign` or `force` in a procedure). Without the parentheses (`if (a = b)`,
`x = a = b`), outside procedural code (a continuous assign, a parameter value, a generate condition), or in one of
those positions, the language rejects it. The answer is read from the syntax alone."""
from __future__ import annotations

from enum import StrEnum

from ..syntax_kinds import (
    FUNCTION_DECLARATION_KIND,
    MODULE_DECLARATION_KIND,
    PARENTHESIZED_EXPRESSION_KIND,
    PROCEDURAL_ASSIGN_STATEMENT_KIND,
    PROCEDURAL_BLOCK_KINDS,
    PROCEDURAL_FORCE_STATEMENT_KIND,
    SIGNAL_EVENT_EXPRESSION_KIND,
    TASK_DECLARATION_KIND,
    TIMING_CONTROL_EXPRESSION_KIND,
    ASSIGNMENT_STATEMENT_PARENT_KINDS,
    FOR_LOOP_STATEMENT_KIND,
    LOOP_GENERATE_KIND,
)
from ..types import SyntaxNode
from ..traversal.visited_once import VisitedOnce
from .node_kind_checks import is_assignment_expression

_PROCEDURAL_KINDS = {*PROCEDURAL_BLOCK_KINDS, FUNCTION_DECLARATION_KIND, TASK_DECLARATION_KIND}
# an assignment expression is illegal inside an event expression and inside a procedural `assign` or `force`
_FORBIDDEN_CONTEXT_KINDS = {SIGNAL_EVENT_EXPRESSION_KIND, PROCEDURAL_ASSIGN_STATEMENT_KIND, PROCEDURAL_FORCE_STATEMENT_KIND}


def is_parenthesized_assignment(raw: object) -> bool:
    """True when the assignment expression is the direct content of a pair of parentheses."""
    return getattr(getattr(raw, "parent", None), "kind", None) == PARENTHESIZED_EXPRESSION_KIND


def _enclosing_context(raw: object) -> tuple[bool, bool]:
    """`(in procedural code, in an event expression or a procedural assign or force)` for the node."""
    forbidden = False
    node = getattr(raw, "parent", None)
    seen = VisitedOnce()
    while isinstance(node, SyntaxNode) and seen.first_time(node):
        kind = getattr(node, "kind", None)
        if kind in _FORBIDDEN_CONTEXT_KINDS:
            forbidden = True
        if kind in _PROCEDURAL_KINDS:
            return True, forbidden
        if kind == MODULE_DECLARATION_KIND:
            return False, forbidden
        node = getattr(node, "parent", None)
    return False, forbidden


def is_in_procedural_code(raw: object) -> bool:
    """True when the node sits inside a procedural block (`initial`, `always*`, `final`), a function or a task."""
    return _enclosing_context(raw)[0]


def has_timing_control(raw: object) -> bool:
    """True when the assignment carries a timing control (`a = #1 b`): a blocking assignment in an expression may not."""
    return getattr(getattr(raw, "right", None), "kind", None) == TIMING_CONTROL_EXPRESSION_KIND


def assignment_expression_is_rejected(raw: object) -> bool:
    """True when the language rejects this assignment used as an expression: it is not parenthesized, it is not in
    procedural code, it has a timing control, or it sits in an event expression or a procedural `assign` or `force`."""
    in_procedural, forbidden = _enclosing_context(raw)
    return not is_parenthesized_assignment(raw) or not in_procedural or forbidden or has_timing_control(raw)


def is_loop_control_assignment(raw: object) -> bool:
    """True for an assignment in the header of a `for` loop or a loop generate (`i = 0`, `i = i + 1`,
    `i++`, `j += 1`): it counts the iterations, and the loop body writes the data. The cause is the parent
    construct: a header expression hangs off the loop statement, a body statement off an expression statement."""
    return is_assignment_expression(raw) and getattr(getattr(raw, "parent", None), "kind", None) in (
        FOR_LOOP_STATEMENT_KIND,
        LOOP_GENERATE_KIND,
    )


def is_assignment_inside_expression(raw: object) -> bool:
    """True for an assignment operator nested in a larger expression, e.g. `(a = b) ? x : y`."""
    if not is_assignment_expression(raw) or is_loop_control_assignment(raw):
        return False
    parent = getattr(raw, "parent", None)
    return parent is not None and getattr(parent, "kind", None) not in ASSIGNMENT_STATEMENT_PARENT_KINDS


class ExpressionAssignmentUse(StrEnum):
    """How the language treats an assignment nested in a larger expression. The two members are the only answers, so a
    check for one is a check against the other."""

    REJECTED = "rejected"  # the language rejects it: not parenthesized, not in procedural code, a timing control, or a forbidden context
    ACCEPTED = "accepted"  # the language accepts it: parenthesized, in procedural code, none of those


def assignment_expression_use(raw: object) -> ExpressionAssignmentUse | None:
    """`REJECTED` or `ACCEPTED` for an assignment operator nested in a larger expression (`if (a = b)`,
    `(a = b) ? x : y`), None for any other node, a statement-level assignment, or a loop-header assignment."""
    if not is_assignment_inside_expression(raw):
        return None
    return ExpressionAssignmentUse.REJECTED if assignment_expression_is_rejected(raw) else ExpressionAssignmentUse.ACCEPTED
