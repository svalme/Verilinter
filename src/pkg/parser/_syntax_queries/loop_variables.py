"""Whether a loop variable can ever be negative, read from the loop's header and body.

A `for` loop variable that starts at a non-negative constant, is only counted up in the header and is not written in
the body never holds a negative value, so a signed variable compared with an unsigned operand is read the same either
way."""
from __future__ import annotations

from ..syntax_kinds import (
    ADD_ASSIGNMENT_KIND,
    ASSIGNMENT_KINDS,
    FOR_LOOP_STATEMENT_KIND,
    POSTINCREMENT_EXPRESSION_KIND,
    PREINCREMENT_EXPRESSION_KIND,
    READ_WRITE_UNARY_KINDS,
)
from ..types import SyntaxNode
from .expressions.constant_evaluation import evaluate_constant_expression
from .expressions.operand_shapes import unwrap_parentheses
from .shared import identifier_name

_INCREMENTS = frozenset({POSTINCREMENT_EXPRESSION_KIND, PREINCREMENT_EXPRESSION_KIND})
_MAX_DEPTH = 64
_MAX_NODES = 20000


def _declared_name(initializer: object) -> str | None:
    """The variable a `for` initializer declares or assigns: `int j = 0` declares `j`, `i = 0` assigns `i`."""
    declarator = getattr(initializer, "declarator", None)
    if declarator is not None:
        return identifier_name(getattr(declarator, "name", None))
    return identifier_name(getattr(initializer, "left", None))


def _initial_value(initializer: object) -> int | None:
    declarator = getattr(initializer, "declarator", None)
    if declarator is not None:
        value = getattr(getattr(declarator, "initializer", None), "expr", None)
        return evaluate_constant_expression(value) if value is not None else None
    return evaluate_constant_expression(getattr(initializer, "right", None))


def _counts_up(step: object, name: str) -> bool:
    """`name++`, `++name`, `name += c` with a non-negative constant `c`, or `name = name + c` likewise."""
    kind = getattr(step, "kind", None)
    if kind in _INCREMENTS:
        return identifier_name(getattr(step, "operand", None)) == name
    if kind == ADD_ASSIGNMENT_KIND:
        amount = evaluate_constant_expression(getattr(step, "right", None))
        return identifier_name(getattr(step, "left", None)) == name and isinstance(amount, int) and amount >= 0
    if getattr(step, "left", None) is not None and identifier_name(getattr(step, "left", None)) == name:
        right = unwrap_parentheses(getattr(step, "right", None))
        left_operand, right_operand = getattr(right, "left", None), getattr(right, "right", None)
        if identifier_name(left_operand) == name and str(getattr(right, "kind", "")).endswith("AddExpression"):
            amount = evaluate_constant_expression(right_operand)
            return isinstance(amount, int) and amount >= 0
    return False


def _written_in(body: object, name: str) -> bool:
    """True when a statement under `body` assigns, increments or decrements `name`."""
    pending = [body]
    visited = 0
    while pending and visited < _MAX_NODES:
        node = pending.pop()
        visited += 1
        kind = getattr(node, "kind", None)
        if kind in ASSIGNMENT_KINDS and identifier_name(getattr(node, "left", None)) == name:
            return True
        if kind in READ_WRITE_UNARY_KINDS and identifier_name(getattr(node, "operand", None)) == name:
            return True
        if isinstance(node, SyntaxNode):
            pending.extend(child for child in node if isinstance(child, SyntaxNode))
    return visited >= _MAX_NODES  # too large to read: say it may be written


def is_non_negative_loop_variable(expr: object) -> bool:
    """True when `expr` names the variable of an enclosing `for` loop that starts at a non-negative constant, is only
    counted up in the loop header and is not written in the loop body."""
    name = identifier_name(unwrap_parentheses(expr))
    if not name:
        return False
    node = getattr(expr, "parent", None)
    depth = 0
    while node is not None and depth < _MAX_DEPTH:
        depth += 1
        if getattr(node, "kind", None) == FOR_LOOP_STATEMENT_KIND:
            for initializer in getattr(node, "initializers", []):
                if _declared_name(initializer) != name:
                    continue
                start = _initial_value(initializer)
                steps = [step for step in getattr(node, "steps", []) if identifier_name(getattr(step, "operand", None) or getattr(step, "left", None)) == name]
                return (
                    isinstance(start, int)
                    and start >= 0
                    and bool(steps)
                    and all(_counts_up(step, name) for step in steps)
                    and not _written_in(getattr(node, "statement", None), name)
                )
        node = getattr(node, "parent", None)
    return False
