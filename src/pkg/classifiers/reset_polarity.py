"""Which branch of a conditional asserts a reset, read from the edge the reset is listed with.

A reset listed as `negedge rst_n` is asserted when `rst_n` is 0; `posedge rst` when `rst` is 1. A condition that is
true exactly when the signal is at that level makes the `if` branch the reset branch; a condition that is true at
the other level makes the `else` branch the reset branch. The code states the level, so nothing is guessed. A
condition this module does not read, and a reset with no edge (a synchronous reset), has no answer: `None`."""
from __future__ import annotations

from enum import StrEnum

from ..parser.syntax_kinds import (
    CASE_EQUALITY_EXPRESSION_KIND,
    CASE_INEQUALITY_EXPRESSION_KIND,
    EQUALITY_EXPRESSION_KIND,
    INEQUALITY_EXPRESSION_KIND,
    INTEGER_LITERAL_EXPRESSION_KIND,
    INTEGER_VECTOR_EXPRESSION_KIND,
    LOGICAL_AND_EXPRESSION_KIND,
    UNARY_BITWISE_NOT_EXPRESSION_KIND,
    UNARY_LOGICAL_NOT_EXPRESSION_KIND,
    UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND,
)
from ..parser.traversal.visited_once import VisitedOnce
from ..parser.syntax import unwrap_parentheses
from ..parser._syntax_queries.procedural.blocks import reference_path
from ..parser.syntax import EdgeKind

class ResetBranch(StrEnum):
    """The branch of a conditional in which a reset is asserted."""

    THEN = "then"
    ELSE = "else"


_ACTIVE_LEVEL = {EdgeKind.POSEDGE: 1, EdgeKind.NEGEDGE: 0}
_EQUALITY_KINDS = (EQUALITY_EXPRESSION_KIND, CASE_EQUALITY_EXPRESSION_KIND)
_INEQUALITY_KINDS = (INEQUALITY_EXPRESSION_KIND, CASE_INEQUALITY_EXPRESSION_KIND)
_NEGATION_KINDS = (UNARY_LOGICAL_NOT_EXPRESSION_KIND, UNARY_BITWISE_NOT_EXPRESSION_KIND)


def _literal_bit(expr: object) -> int | None:
    """0 or 1 for a literal that is 0 or 1 in any base (`0`, `1'b1`, `4'd0`, `'0`), else `None`."""
    kind = getattr(expr, "kind", None)
    if kind == INTEGER_LITERAL_EXPRESSION_KIND:
        token = getattr(expr, "literal", None)
    elif kind == INTEGER_VECTOR_EXPRESSION_KIND:
        token = getattr(expr, "value", None)
    elif kind == UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND:
        token = getattr(expr, "literal", None)
    else:
        return None
    text = str(getattr(token, "valueText", "")).lstrip("'")
    return int(text) if text in ("0", "1") else None


def _signal_level_when_true(expr: object) -> tuple[str, int] | None:
    """`(signal path, the level the signal has when `expr` is true)` for a bare signal, its negation, or a
    comparison of it with a 0 or 1 literal; `None` for any other expression."""
    flips = 0
    seen = VisitedOnce()
    expr = unwrap_parentheses(expr)
    while getattr(expr, "kind", None) in _NEGATION_KINDS and seen.first_time(expr):
        flips += 1
        expr = unwrap_parentheses(getattr(expr, "operand", None))
    kind = getattr(expr, "kind", None)
    if kind in _EQUALITY_KINDS or kind in _INEQUALITY_KINDS:
        left, right = unwrap_parentheses(getattr(expr, "left", None)), unwrap_parentheses(getattr(expr, "right", None))
        path, bit = reference_path(left), _literal_bit(right)
        if path is None or bit is None:
            path, bit = reference_path(right), _literal_bit(left)
        if path is None or bit is None:
            return None
        level = bit if kind in _EQUALITY_KINDS else 1 - bit
    else:
        path, level = reference_path(expr), 1
        if path is None:
            return None
    return path, level ^ (flips % 2)


def _conjuncts(condition: object) -> list[object]:
    """The operands of a chain of `&&`, left to right; any other expression is its own single operand."""
    operands: list[object] = []
    pending = [condition]
    seen = VisitedOnce()
    while pending:
        node = unwrap_parentheses(pending.pop())
        if not seen.first_time(node):
            continue
        if getattr(node, "kind", None) == LOGICAL_AND_EXPRESSION_KIND:
            pending.extend((getattr(node, "right", None), getattr(node, "left", None)))
        else:
            operands.append(node)
    return operands


def asserted_branch(condition: object, signal: str, edge: EdgeKind | None) -> ResetBranch | None:
    """`ResetBranch.THEN` when the `if` branch of a conditional on `condition` is the one where `signal` is asserted,
    `ResetBranch.ELSE` when the `else` branch is, `None` when the condition or the edge does not say.

    A conjunction answers `THEN` when one conjunct does (the branch runs only with the reset asserted); it never
    answers `ELSE`, because the `else` branch also runs when only the other conjunct is false."""
    level = _ACTIVE_LEVEL.get(edge)
    if level is None:
        return None
    operands = _conjuncts(condition)
    answers = []
    for operand in operands:
        term = _signal_level_when_true(operand)
        if term is not None and term[0] == signal:
            answers.append(ResetBranch.THEN if term[1] == level else ResetBranch.ELSE)
    if len(operands) == 1:
        return answers[0] if answers else None
    return ResetBranch.THEN if ResetBranch.THEN in answers else None
