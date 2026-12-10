"""Build the `ExprShape` of an expression from its syntax, with no scope and no compilation.

A name, select, concatenation, replication, cast, call or sized literal is one leaf, found by the key of its source text
(`source_keys/keys.py`). An operator that takes the width of its surroundings becomes a node over the shapes of its
operands, and an unsized literal becomes a `WidthlessLiteral`. Parentheses are removed. Anything that cannot be keyed
(text written across two macro uses, macro nesting too deep) makes the whole shape None, which is the unknown result:
no part of the answer is guessed.
"""
from __future__ import annotations

from dataclasses import replace

from ...parser.node_access import kind_of
from ...source_keys.keys import source_key
from ...parser.syntax import conditional_arms, constant_integer_value, literal_width_and_signed, unwrap_parentheses
from ...parser.syntax_kinds import (
    ADD_EXPRESSION_KIND,
    ARITHMETIC_SHIFT_LEFT_EXPRESSION_KIND,
    ARITHMETIC_SHIFT_RIGHT_EXPRESSION_KIND,
    BINARY_AND_EXPRESSION_KIND,
    BINARY_OR_EXPRESSION_KIND,
    BINARY_XNOR_EXPRESSION_KIND,
    BINARY_XOR_EXPRESSION_KIND,
    DIVIDE_EXPRESSION_KIND,
    DOUBLE_COLON_TOKEN_KIND,
    IDENTIFIER_NAME_KIND,
    SCOPED_NAME_KIND,
    STRING_LITERAL_EXPRESSION_KIND,
    LOGICAL_SHIFT_LEFT_EXPRESSION_KIND,
    LOGICAL_SHIFT_RIGHT_EXPRESSION_KIND,
    MOD_EXPRESSION_KIND,
    MULTIPLY_EXPRESSION_KIND,
    POWER_EXPRESSION_KIND,
    SUBTRACT_EXPRESSION_KIND,
    UNARY_BITWISE_NOT_EXPRESSION_KIND,
    UNARY_MINUS_EXPRESSION_KIND,
    UNARY_PLUS_EXPRESSION_KIND,
)
from .width_shapes import (
    MAX_SHAPE_DEPTH,
    BinaryShape,
    BinaryShapeOp,
    ConditionalShape,
    ExprShape,
    Leaf,
    UnaryShape,
    UnaryShapeOp,
    WidthlessLiteral,
)

_BINARY_OPS = {
    ADD_EXPRESSION_KIND: BinaryShapeOp.ADD,
    SUBTRACT_EXPRESSION_KIND: BinaryShapeOp.SUB,
    MULTIPLY_EXPRESSION_KIND: BinaryShapeOp.MUL,
    DIVIDE_EXPRESSION_KIND: BinaryShapeOp.DIV,
    MOD_EXPRESSION_KIND: BinaryShapeOp.MOD,
    BINARY_AND_EXPRESSION_KIND: BinaryShapeOp.BIT_AND,
    BINARY_OR_EXPRESSION_KIND: BinaryShapeOp.BIT_OR,
    BINARY_XOR_EXPRESSION_KIND: BinaryShapeOp.BIT_XOR,
    BINARY_XNOR_EXPRESSION_KIND: BinaryShapeOp.BIT_XNOR,
    POWER_EXPRESSION_KIND: BinaryShapeOp.POWER,
    LOGICAL_SHIFT_LEFT_EXPRESSION_KIND: BinaryShapeOp.SHIFT_LEFT,
    LOGICAL_SHIFT_RIGHT_EXPRESSION_KIND: BinaryShapeOp.SHIFT_RIGHT,
    ARITHMETIC_SHIFT_LEFT_EXPRESSION_KIND: BinaryShapeOp.ARITHMETIC_SHIFT_LEFT,
    ARITHMETIC_SHIFT_RIGHT_EXPRESSION_KIND: BinaryShapeOp.ARITHMETIC_SHIFT_RIGHT,
}
_UNARY_OPS = {
    UNARY_PLUS_EXPRESSION_KIND: UnaryShapeOp.PLUS,
    UNARY_MINUS_EXPRESSION_KIND: UnaryShapeOp.MINUS,
    UNARY_BITWISE_NOT_EXPRESSION_KIND: UnaryShapeOp.BIT_NOT,
}


def leaf_for_range(source_range: object, is_name: bool, manager: object) -> Leaf | None:
    """The leaf for the source text in `source_range`, or None when it has no key."""
    key = source_key(manager, source_range)
    return None if key is None else Leaf(key.path, (key.start, key.end), is_name, key.call_site)


def _is_one_name(expr: object, kind: object) -> bool:
    """True for a bare name and for a name qualified with a package (`pk::NAME`): the compiler has one named value over
    the whole text. A member access (`a.b`) is not one: its named value is the base."""
    if kind == IDENTIFIER_NAME_KIND:
        return True
    return kind == SCOPED_NAME_KIND and kind_of(getattr(expr, "separator", None)) == DOUBLE_COLON_TOKEN_KIND


def build_shape(expr: object, manager: object, depth: int = 0) -> ExprShape | None:
    """The shape of `expr`, or None when any part of it is unknown. `manager` is the source manager of the syntax tree."""
    if expr is None or depth >= MAX_SHAPE_DEPTH:
        return None
    expr = unwrap_parentheses(expr)
    kind = kind_of(expr)
    binary_op = _BINARY_OPS.get(kind)
    if binary_op is not None:
        left = build_shape(expr.left, manager, depth + 1)
        right = build_shape(expr.right, manager, depth + 1)
        return None if left is None or right is None else BinaryShape(binary_op, left, right)
    unary_op = _UNARY_OPS.get(kind)
    if unary_op is not None:
        operand = build_shape(expr.operand, manager, depth + 1)
        return None if operand is None else UnaryShape(unary_op, operand)
    arms = conditional_arms(expr)
    if arms is not None:
        then = build_shape(arms[0], manager, depth + 1)
        otherwise = build_shape(arms[1], manager, depth + 1)
        return None if then is None or otherwise is None else ConditionalShape(then, otherwise)
    literal = literal_width_and_signed(expr)
    if literal is not None and literal[0] is None:
        return WidthlessLiteral(constant_integer_value(expr), bool(literal[1]))
    leaf = leaf_for_range(expr.sourceRange, _is_one_name(expr, kind), manager)
    return replace(leaf, is_string=True) if leaf is not None and kind == STRING_LITERAL_EXPRESSION_KIND else leaf
