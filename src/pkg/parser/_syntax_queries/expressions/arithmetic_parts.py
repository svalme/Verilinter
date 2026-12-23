"""The parts of an addition, subtraction, multiplication or negation, without evaluating it."""
from __future__ import annotations

from enum import StrEnum

from ...node_access import kind_of
from ...syntax_kinds import (
    ADD_EXPRESSION_KIND,
    MULTIPLY_EXPRESSION_KIND,
    SUBTRACT_EXPRESSION_KIND,
    UNARY_MINUS_EXPRESSION_KIND,
)
from .operand_shapes import unwrap_parentheses


class Arithmetic(StrEnum):
    ADD = "add"
    SUBTRACT = "subtract"
    MULTIPLY = "multiply"
    NEGATE = "negate"


_BINARY = {
    ADD_EXPRESSION_KIND: Arithmetic.ADD,
    SUBTRACT_EXPRESSION_KIND: Arithmetic.SUBTRACT,
    MULTIPLY_EXPRESSION_KIND: Arithmetic.MULTIPLY,
}


def arithmetic_parts(expr: object) -> tuple[Arithmetic, object, object | None] | None:
    """`(operator, left, right)` for `left + right`, `left - right` and `left * right`, and `(NEGATE, operand, None)` for
    `-operand`, with parentheses around the expression and around each operand removed. None for any other expression."""
    expr = unwrap_parentheses(expr)
    kind = kind_of(expr)
    if kind in _BINARY:
        left, right = getattr(expr, "left", None), getattr(expr, "right", None)
        if left is None or right is None:
            return None
        return _BINARY[kind], unwrap_parentheses(left), unwrap_parentheses(right)
    if kind == UNARY_MINUS_EXPRESSION_KIND:
        operand = getattr(expr, "operand", None)
        return (Arithmetic.NEGATE, unwrap_parentheses(operand), None) if operand is not None else None
    return None
