"""The constant value of a shape, when every part of it has one in the instance behind a lookup.

A leaf is constant when the compiler gave it a value in that instance (a parameter, a localparam, a literal); the operators
between constants are computed here with plain integers. A value that cannot be told (a runtime operand, `~`, a
division by zero, an exponent or a shift too large to be a width) is None, and a result is never guessed.
"""
from __future__ import annotations

from collections.abc import Callable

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

ConstantLookup = Callable[[Leaf], int | None]
"""Answers the compile-time value of a leaf in one instance, or None when it has none there."""

_MAX_BITS = 4096  # an exponent or a shift past this is not a width of any design, and is not computed


def shape_constant(shape: ExprShape, constant_of: ConstantLookup, depth: int = 0) -> int | None:
    """The value of `shape` when it is a constant in the instance behind `constant_of`, else None."""
    if depth >= MAX_SHAPE_DEPTH:
        return None
    if isinstance(shape, Leaf):
        return constant_of(shape)
    if isinstance(shape, WidthlessLiteral):
        return shape.value
    if isinstance(shape, UnaryShape):
        operand = shape_constant(shape.operand, constant_of, depth + 1)
        if operand is None or shape.op is UnaryShapeOp.BIT_NOT:
            return None
        return -operand if shape.op is UnaryShapeOp.MINUS else operand
    if isinstance(shape, BinaryShape):
        left = shape_constant(shape.left, constant_of, depth + 1)
        right = shape_constant(shape.right, constant_of, depth + 1)
        return None if left is None or right is None else _binary(shape.op, left, right)
    return None  # a conditional with a runtime condition has no one value


def is_non_negative_constant(shape: ExprShape, constant_of: ConstantLookup, depth: int = 0) -> bool:
    """True when every value `shape` can take is a constant that is not negative: it has a value that is at least zero,
    or it is a conditional whose arms all are (`c ? 8 : 9`). Such a value reads the same signed or unsigned."""
    if depth >= MAX_SHAPE_DEPTH:
        return False
    if isinstance(shape, ConditionalShape):
        return is_non_negative_constant(shape.then, constant_of, depth + 1) and is_non_negative_constant(
            shape.otherwise, constant_of, depth + 1
        )
    value = shape_constant(shape, constant_of, depth + 1)
    return value is not None and value >= 0


def _binary(op: BinaryShapeOp, left: int, right: int) -> int | None:
    if op is BinaryShapeOp.ADD:
        return left + right
    if op is BinaryShapeOp.SUB:
        return left - right
    if op is BinaryShapeOp.MUL:
        return left * right
    if op in (BinaryShapeOp.DIV, BinaryShapeOp.MOD):
        if right == 0:
            return None
        quotient = abs(left) // abs(right) * (1 if (left < 0) == (right < 0) else -1)  # truncates toward zero
        return quotient if op is BinaryShapeOp.DIV else left - quotient * right
    if op is BinaryShapeOp.POWER:
        return left**right if 0 <= right <= _MAX_BITS and abs(left) <= _MAX_BITS else None
    if op in (BinaryShapeOp.SHIFT_LEFT, BinaryShapeOp.ARITHMETIC_SHIFT_LEFT):
        return left << right if 0 <= right <= _MAX_BITS else None
    if op in (BinaryShapeOp.SHIFT_RIGHT, BinaryShapeOp.ARITHMETIC_SHIFT_RIGHT):
        return left >> right if 0 <= right <= _MAX_BITS else None
    return None
