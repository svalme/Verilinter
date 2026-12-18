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
from ...parser.syntax import (
    conditional_arms,
    constant_integer_value,
    literal_width_and_signed,
    plain_condition,
    signedness_cast,
    unwrap_parentheses,
)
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


def condition_leaf(condition: object, manager: object) -> Leaf | None:
    """The leaf of a condition: its text, with the parentheses around it removed. None when there is no condition (it is not
    one plain expression) or it has no key."""
    if condition is None:
        return None
    condition = unwrap_parentheses(condition)
    return leaf_for_range(condition.sourceRange, _is_one_name(condition, kind_of(condition)), manager)


def build_shape(expr: object, manager: object) -> ExprShape | None:
    """The shape of `expr`, or None when any part of it is unknown. `manager` is the source manager of the syntax tree."""
    return _build(expr, manager, 0, False, None)


def build_shape_with_capacity(expr: object, manager: object) -> tuple[ExprShape | None, ExprShape | None, bool]:
    """`(shape, capacity shape, differs)` of `expr`. A signedness cast (`$signed(x)`, `unsigned'(x)`) changes the sign and
    leaves the width and the bits as they are, so for arithmetic capacity a cast around a product still holds the whole
    product. The capacity shape is the shape with every such cast removed, built only when the expression holds one
    (`differs`); otherwise it is None and the shape serves for both."""
    seen: list[bool] = []
    shape = _build(expr, manager, 0, False, seen)
    if not seen:
        return shape, None, False
    return shape, _build(expr, manager, 0, True, None), True


def _build(expr: object, manager: object, depth: int, through_casts: bool, seen_casts: list[bool] | None) -> ExprShape | None:
    if expr is None or depth >= MAX_SHAPE_DEPTH:
        return None
    expr = unwrap_parentheses(expr)
    cast = signedness_cast(expr)
    if cast is not None:
        if through_casts:
            return _build(cast[0], manager, depth + 1, True, None)
        if seen_casts is not None:
            seen_casts.append(True)
    kind = kind_of(expr)
    binary_op = _BINARY_OPS.get(kind)
    if binary_op is not None:
        left = _build(expr.left, manager, depth + 1, through_casts, seen_casts)
        right = _build(expr.right, manager, depth + 1, through_casts, seen_casts)
        return None if left is None or right is None else BinaryShape(binary_op, left, right)
    unary_op = _UNARY_OPS.get(kind)
    if unary_op is not None:
        operand = _build(expr.operand, manager, depth + 1, through_casts, seen_casts)
        return None if operand is None else UnaryShape(unary_op, operand)
    arms = conditional_arms(expr)
    if arms is not None:
        then = _build(arms[0], manager, depth + 1, through_casts, seen_casts)
        otherwise = _build(arms[1], manager, depth + 1, through_casts, seen_casts)
        return None if then is None or otherwise is None else ConditionalShape(then, otherwise, condition_leaf(plain_condition(expr), manager))
    literal = literal_width_and_signed(expr)
    if literal is not None and literal[0] is None:
        return WidthlessLiteral(constant_integer_value(expr), bool(literal[1]))
    leaf = leaf_for_range(expr.sourceRange, _is_one_name(expr, kind), manager)
    return replace(leaf, is_string=True) if leaf is not None and kind == STRING_LITERAL_EXPRESSION_KIND else leaf
