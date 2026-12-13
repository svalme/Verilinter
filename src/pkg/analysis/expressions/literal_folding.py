"""Folding an expression made only of literals to an integer, from the syntax alone.

No scope is read: a name, a package-qualified name, `$bits` or any other leaf that is not a literal makes the answer
`None`. Whether a parameter has a value is a question for the elaborated design, not for this module.
"""
from __future__ import annotations

from ...parser.node_access import kind_of
from ...parser.syntax import constant_integer_value, is_conditional_statement, unwrap_parentheses
from ...parser.syntax_kinds import (
    ADD_EXPRESSION_KIND,
    ARITHMETIC_SHIFT_LEFT_EXPRESSION_KIND,
    ARITHMETIC_SHIFT_RIGHT_EXPRESSION_KIND,
    BINARY_AND_EXPRESSION_KIND,
    BINARY_OR_EXPRESSION_KIND,
    BINARY_XOR_EXPRESSION_KIND,
    CASE_EQUALITY_EXPRESSION_KIND,
    CASE_INEQUALITY_EXPRESSION_KIND,
    CAST_EXPRESSION_KIND,
    CONDITIONAL_EXPRESSION_KIND,
    DIVIDE_EXPRESSION_KIND,
    EQUALITY_EXPRESSION_KIND,
    GREATER_THAN_EQUAL_EXPRESSION_KIND,
    GREATER_THAN_EXPRESSION_KIND,
    INEQUALITY_EXPRESSION_KIND,
    INTEGER_TYPE_KINDS,
    INVOCATION_EXPRESSION_KIND,
    LESS_THAN_EQUAL_EXPRESSION_KIND,
    LESS_THAN_EXPRESSION_KIND,
    LOGICAL_AND_EXPRESSION_KIND,
    LOGICAL_OR_EXPRESSION_KIND,
    LOGICAL_SHIFT_LEFT_EXPRESSION_KIND,
    LOGICAL_SHIFT_RIGHT_EXPRESSION_KIND,
    MOD_EXPRESSION_KIND,
    MULTIPLY_EXPRESSION_KIND,
    POWER_EXPRESSION_KIND,
    SIGNED_CAST_EXPRESSION_KIND,
    SUBTRACT_EXPRESSION_KIND,
    UNARY_BITWISE_NOT_EXPRESSION_KIND,
    UNARY_LOGICAL_NOT_EXPRESSION_KIND,
    UNARY_MINUS_EXPRESSION_KIND,
    UNARY_PLUS_EXPRESSION_KIND,
    UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND,
    WILDCARD_EQUALITY_EXPRESSION_KIND,
    WILDCARD_INEQUALITY_EXPRESSION_KIND,
)
from ...parser.traversal.iterative_recursion import iterative
from ...parser.types import SyntaxNode

# Guards on the operands that Python would otherwise take to a huge number.
_MAX_POWER_EXPONENT = 64
_MAX_LEFT_SHIFT = 128

_EQUALITY_KINDS = (EQUALITY_EXPRESSION_KIND, CASE_EQUALITY_EXPRESSION_KIND, WILDCARD_EQUALITY_EXPRESSION_KIND)
_INEQUALITY_KINDS = (INEQUALITY_EXPRESSION_KIND, CASE_INEQUALITY_EXPRESSION_KIND, WILDCARD_INEQUALITY_EXPRESSION_KIND)

_SIMPLE_BINARY = {
    ADD_EXPRESSION_KIND: lambda left, right: left + right,
    SUBTRACT_EXPRESSION_KIND: lambda left, right: left - right,
    MULTIPLY_EXPRESSION_KIND: lambda left, right: left * right,
    BINARY_AND_EXPRESSION_KIND: lambda left, right: left & right,
    BINARY_OR_EXPRESSION_KIND: lambda left, right: left | right,
    BINARY_XOR_EXPRESSION_KIND: lambda left, right: left ^ right,
    LESS_THAN_EXPRESSION_KIND: lambda left, right: int(left < right),
    LESS_THAN_EQUAL_EXPRESSION_KIND: lambda left, right: int(left <= right),
    GREATER_THAN_EXPRESSION_KIND: lambda left, right: int(left > right),
    GREATER_THAN_EQUAL_EXPRESSION_KIND: lambda left, right: int(left >= right),
    LOGICAL_AND_EXPRESSION_KIND: lambda left, right: int(bool(left) and bool(right)),
    LOGICAL_OR_EXPRESSION_KIND: lambda left, right: int(bool(left) or bool(right)),
}


def _fold_binary(kind: object, left: int, right: int) -> int | None:
    """The value of `left <operator> right`, or None for an operator not folded or an operand it is not defined for."""
    simple = _SIMPLE_BINARY.get(kind)
    if simple is not None:
        return simple(left, right)
    if kind == DIVIDE_EXPRESSION_KIND:
        return left // right if right != 0 else None
    if kind == MOD_EXPRESSION_KIND:
        return left % right if right != 0 else None
    if kind == POWER_EXPRESSION_KIND:
        return left**right if 0 <= right <= _MAX_POWER_EXPONENT else None
    if kind in (LOGICAL_SHIFT_LEFT_EXPRESSION_KIND, ARITHMETIC_SHIFT_LEFT_EXPRESSION_KIND):
        return left << right if 0 <= right <= _MAX_LEFT_SHIFT else None
    if kind in (LOGICAL_SHIFT_RIGHT_EXPRESSION_KIND, ARITHMETIC_SHIFT_RIGHT_EXPRESSION_KIND):
        return left >> right if right >= 0 else None
    if kind in _EQUALITY_KINDS:
        return int(left == right)
    if kind in _INEQUALITY_KINDS:
        return int(left != right)
    return None


def _unary_operand(expr: object) -> object:
    return getattr(expr, "operand", None) or getattr(expr, "expression", None)


def _unbased_unsized_value(expr: object) -> int | None:
    """0 or 1 for `'0` and `'1`; `'x` and `'z` have no integer value."""
    text = str(getattr(expr, "literal", "")).strip().lstrip("'")
    return {"0": 0, "1": 1}.get(text)


def _clog2_argument(expr: object) -> object:
    """The one argument of a `$clog2(...)` call, or None when `expr` is another call."""
    left = getattr(expr, "left", None)
    name = getattr(getattr(left, "systemIdentifier", None), "valueText", None) or str(left).strip()
    parameters = getattr(getattr(expr, "arguments", None), "parameters", None)
    if name != "$clog2" or not parameters or len(parameters) != 1:
        return None
    return getattr(parameters[0], "expr", getattr(parameters[0], "expression", None))


@iterative(default=None)
def fold_literal_expression(expr: object) -> int | None:
    """The integer an expression of literals alone has, or None when any leaf is not a literal.

    Folds integer and unbased unsized literals, `+ - ~ !` and the binary arithmetic, bitwise, shift, comparison and
    logical operators, `? :`, a cast that keeps the value, and `$clog2`. Both operands of `&&`, `||` and `? :` are
    folded, so `0 && name` is unknown, as is `1 ? name : 0`.
    """
    if not isinstance(expr, SyntaxNode):
        return None
    expr = unwrap_parentheses(expr)
    kind = kind_of(expr)

    literal = constant_integer_value(expr)
    if literal is not None:
        return literal
    if kind == UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND:
        return _unbased_unsized_value(expr)

    if kind == SIGNED_CAST_EXPRESSION_KIND:
        return (yield fold_literal_expression.descend(getattr(expr, "inner", None)))
    if kind == CAST_EXPRESSION_KIND and kind_of(getattr(expr, "left", None)) in INTEGER_TYPE_KINDS:
        return (yield fold_literal_expression.descend(getattr(expr, "right", None)))

    if kind == UNARY_PLUS_EXPRESSION_KIND:
        return (yield fold_literal_expression.descend(_unary_operand(expr)))
    if kind in (UNARY_MINUS_EXPRESSION_KIND, UNARY_BITWISE_NOT_EXPRESSION_KIND, UNARY_LOGICAL_NOT_EXPRESSION_KIND):
        value = yield fold_literal_expression.descend(_unary_operand(expr))
        if value is None:
            return None
        if kind == UNARY_MINUS_EXPRESSION_KIND:
            return -value
        return ~value if kind == UNARY_BITWISE_NOT_EXPRESSION_KIND else int(value == 0)

    if kind == INVOCATION_EXPRESSION_KIND:
        argument = _clog2_argument(expr)
        value = (yield fold_literal_expression.descend(argument)) if argument is not None else None
        return None if value is None else ((value - 1).bit_length() if value > 0 else 0)

    if kind == CONDITIONAL_EXPRESSION_KIND:
        condition = getattr(expr, "predicate", None) or getattr(expr, "condition", None)
        conditions = getattr(condition, "conditions", None)
        condition_expr = getattr(conditions[0], "expr", None) if conditions else condition
        taken = yield fold_literal_expression.descend(condition_expr)
        if taken is None:
            return None
        branch = getattr(expr, "left" if taken != 0 else "right", None)
        return (yield fold_literal_expression.descend(branch))

    if kind in _SIMPLE_BINARY or kind in (
        DIVIDE_EXPRESSION_KIND,
        MOD_EXPRESSION_KIND,
        POWER_EXPRESSION_KIND,
        LOGICAL_SHIFT_LEFT_EXPRESSION_KIND,
        ARITHMETIC_SHIFT_LEFT_EXPRESSION_KIND,
        LOGICAL_SHIFT_RIGHT_EXPRESSION_KIND,
        ARITHMETIC_SHIFT_RIGHT_EXPRESSION_KIND,
        *_EQUALITY_KINDS,
        *_INEQUALITY_KINDS,
    ):
        left = yield fold_literal_expression.descend(getattr(expr, "left", None))
        right = yield fold_literal_expression.descend(getattr(expr, "right", None))
        if left is None or right is None:
            return None
        return _fold_binary(kind, left, right)

    return None


def is_literal_expression(expr: object) -> bool:
    """True when `expr` is made of literals alone: it folds to an integer, or it is an unbased unsized literal (`'x` has
    no integer value but is a literal all the same)."""
    expr = unwrap_parentheses(expr)
    return kind_of(expr) == UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND or fold_literal_expression(expr) is not None


def has_literal_condition(raw: object) -> bool:
    """True for a procedural `if` with a condition made of literals alone (`1`, `'0`, `1 == 0`). A name is never folded,
    so a parameter condition is not reported. A `generate if` is another syntax kind and is excluded."""
    if not is_conditional_statement(raw):
        return False
    predicate = getattr(raw, "predicate", None)
    return any(is_literal_expression(getattr(condition, "expr", None)) for condition in getattr(predicate, "conditions", None) or [])
