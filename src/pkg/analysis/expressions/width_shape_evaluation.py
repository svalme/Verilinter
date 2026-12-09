"""Combine the widths of an expression's leaves into the width of the whole expression.

The leaves come from one elaborated instance, passed in as a lookup; nothing here reads a syntax tree or a scope. A leaf
the lookup cannot answer, or a shape nested past the depth limit, makes the whole result unknown (None). The result never
falls back to a declared default.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .width_shapes import (
    LEFT_OPERAND_ONLY_OPS,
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


@dataclass(frozen=True)
class ShapeWidth:
    """What is known about an operand or an expression.

    `width` is None for an unsized literal. `lower_bound` is the width of the sized branch of a conditional whose
    other branch is an unsized literal. `value` is the number of an unsized literal.
    """

    width: int | None
    signed: bool
    lower_bound: int | None = None
    value: int | None = None


LeafLookup = Callable[[tuple[int, int], bool], tuple[int, bool] | None]
"""Answers `(width, signed)` for a leaf's span and `is_name`, or None when the instance has no such width."""


def evaluate_shape(shape: ExprShape, lookup: LeafLookup, depth: int = 0) -> ShapeWidth | None:
    """The width and signedness of `shape` in the instance behind `lookup`, or None when a leaf is unknown."""
    if depth >= MAX_SHAPE_DEPTH:
        return None
    if isinstance(shape, Leaf):
        found = lookup(shape.span, shape.is_name)
        return None if found is None else ShapeWidth(found[0], found[1])
    if isinstance(shape, WidthlessLiteral):
        return ShapeWidth(None, shape.signed, value=shape.value)
    if isinstance(shape, UnaryShape):
        operand = evaluate_shape(shape.operand, lookup, depth + 1)
        return None if operand is None else _combine_unary(shape.op, operand)
    if isinstance(shape, BinaryShape):
        left = evaluate_shape(shape.left, lookup, depth + 1)
        right = evaluate_shape(shape.right, lookup, depth + 1)
        return None if left is None or right is None else _combine_binary(shape.op, left, right)
    then = evaluate_shape(shape.then, lookup, depth + 1)
    otherwise = evaluate_shape(shape.otherwise, lookup, depth + 1)
    return None if then is None or otherwise is None else _combine_conditional(then, otherwise)


def _combine_unary(op: UnaryShapeOp, operand: ShapeWidth) -> ShapeWidth:
    value = operand.value
    if op is UnaryShapeOp.MINUS:
        value = None if value is None else -value
    elif op is UnaryShapeOp.BIT_NOT:
        value = None
    return ShapeWidth(operand.width, operand.signed, operand.lower_bound, value)


def _combine_binary(op: BinaryShapeOp, left: ShapeWidth, right: ShapeWidth) -> ShapeWidth:
    if op in LEFT_OPERAND_ONLY_OPS:
        return ShapeWidth(left.width, left.signed)
    widths = [width for width in (left.width, right.width) if width is not None]
    return ShapeWidth(max(widths) if widths else None, left.signed and right.signed)


def _combine_conditional(then: ShapeWidth, otherwise: ShapeWidth) -> ShapeWidth:
    signed = then.signed and otherwise.signed
    if then.width is not None and otherwise.width is not None:
        return ShapeWidth(max(then.width, otherwise.width), signed)
    sized = then.width if then.width is not None else otherwise.width
    return ShapeWidth(None, signed, lower_bound=sized)
