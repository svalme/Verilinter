"""The arithmetic capacity of an expression shape: the bits its operands can fill, which is not the width the language gives it.

`ARITHMETIC_RESULT_TRUNCATION` asks whether the full result of an arithmetic expression fits its target. A sum takes the
widest operand, a product takes the sum of the operand widths, a conditional takes the widest branch, a bitwise operator
the widest operand. A named constant adds the bits of its value, not of its declared type, because the question is whether
bits can be lost. This is a lint policy (the full product, not the carry of a sum), not the sizing of the language, so it
is evaluated apart from `width_shape_evaluation`. It reads no syntax tree and no scope. A leaf the instance has no width for
makes the answer unknown (None).

With `floor` set an unsized literal that is a direct operand of a sum, a product or a conditional adds nothing instead of
making the answer unknown, so the result is a lower bound: the unsized literal takes the width the context gives it and can
only add to it.
"""
from __future__ import annotations

from collections.abc import Callable

from ..expressions.width_shape_evaluation import LeafLookup, evaluate_shape
from ..expressions.width_shapes import (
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

ConstantOf = Callable[[Leaf], int | None]
"""Answers the compile-time value of a leaf in one instance, or None when it has none there."""

_SIMPLE_SHIFT_OPS = frozenset(
    {BinaryShapeOp.SHIFT_LEFT, BinaryShapeOp.SHIFT_RIGHT, BinaryShapeOp.ARITHMETIC_SHIFT_LEFT, BinaryShapeOp.ARITHMETIC_SHIFT_RIGHT}
)
_SUM_OPS = frozenset({BinaryShapeOp.ADD, BinaryShapeOp.SUB})
_BITWISE_OPS = frozenset({BinaryShapeOp.BIT_AND, BinaryShapeOp.BIT_OR, BinaryShapeOp.BIT_XOR, BinaryShapeOp.BIT_XNOR, BinaryShapeOp.BIT_XNOR_REVERSED})


def evaluate_capacity(shape: ExprShape, widths: LeafLookup, constants: ConstantOf, floor: bool = False, depth: int = 0) -> int | None:
    """The capacity of `shape` in the instance behind `widths` and `constants`, or None when it is unknown."""
    if depth >= MAX_SHAPE_DEPTH:
        return None
    if isinstance(shape, Leaf):
        return _leaf_capacity(shape, widths, constants)
    if isinstance(shape, WidthlessLiteral):
        return None
    if isinstance(shape, UnaryShape):
        return evaluate_capacity(shape.operand, widths, constants, floor, depth + 1)
    if isinstance(shape, ConditionalShape):
        return _widest(_conditional_branches(shape), widths, constants, floor, depth + 1)
    if shape.op in _SUM_OPS:
        return _widest(_spine(shape, _SUM_OPS), widths, constants, floor, depth + 1)
    if shape.op is BinaryShapeOp.MUL:
        return _product(_spine(shape, frozenset({BinaryShapeOp.MUL})), widths, constants, floor, depth + 1)
    if shape.op in _BITWISE_OPS:
        return _bitwise(shape, widths, constants, floor, depth + 1)
    # a shift, a power, a division or a remainder is one operand of the sum: its width in its own right
    result = evaluate_shape(shape, widths, depth)
    return None if result is None else result.width


def evaluate_simple_width(shape: ExprShape, widths: LeafLookup, depth: int = 0) -> int | None:
    """The width of the value an expression transfers when it is a plain operand: a name, a select, a concatenation, a cast,
    a call, a sized literal, a shift of one of those, or a conditional of them. An expression that computes a result (a sum, a
    product, a bitwise operator, a unary operator) has no such width, so a rule that counts its capacity does not mistake it
    for an ordinary transfer, and an unsized literal has none either."""
    if depth >= MAX_SHAPE_DEPTH:
        return None
    if isinstance(shape, Leaf):
        found = widths(shape)
        return None if found is None else found[0]
    if isinstance(shape, ConditionalShape):
        branches = [evaluate_simple_width(arm, widths, depth + 1) for arm in _conditional_branches(shape)]
        return None if any(width is None for width in branches) else max(branches)
    if isinstance(shape, BinaryShape) and shape.op in _SIMPLE_SHIFT_OPS:
        return evaluate_simple_width(shape.left, widths, depth + 1)
    return None


def _leaf_capacity(leaf: Leaf, widths: LeafLookup, constants: ConstantOf) -> int | None:
    if leaf.is_name:
        value = constants(leaf)
        if value is not None:
            # a named constant adds the bits of its value: `N = 2` takes two bits whatever its declared type
            bits = value.bit_length() if value >= 0 else (-value - 1).bit_length() + 1
            return max(1, bits)
    found = widths(leaf)
    return None if found is None else found[0]


def _spine(shape: ExprShape, ops: frozenset[BinaryShapeOp]) -> list[ExprShape]:
    """The operands of a chain of operators from `ops` written left to right (`a + b - c`), as one list."""
    operands: list[ExprShape] = []
    pending = shape
    while isinstance(pending, BinaryShape) and pending.op in ops:
        operands.append(pending.right)
        pending = pending.left
    operands.append(pending)
    operands.reverse()
    return operands


def _conditional_branches(shape: ConditionalShape) -> list[ExprShape]:
    """The branches of a conditional and of the conditionals chained on its else side (`c1 ? a : c2 ? b : d`)."""
    branches: list[ExprShape] = []
    pending: ExprShape = shape
    while isinstance(pending, ConditionalShape):
        branches.append(pending.then)
        pending = pending.otherwise
    branches.append(pending)
    return branches


def _counted(operands: list[ExprShape], floor: bool) -> list[ExprShape]:
    return [operand for operand in operands if not (floor and isinstance(operand, WidthlessLiteral))]


def _widest(operands: list[ExprShape], widths: LeafLookup, constants: ConstantOf, floor: bool, depth: int) -> int | None:
    if depth >= MAX_SHAPE_DEPTH:
        return None
    best: int | None = None
    for operand in _counted(operands, floor):
        width = evaluate_capacity(operand, widths, constants, floor, depth + 1)
        if width is None:
            return None
        best = width if best is None else max(best, width)
    return best


def _product(operands: list[ExprShape], widths: LeafLookup, constants: ConstantOf, floor: bool, depth: int) -> int | None:
    if depth >= MAX_SHAPE_DEPTH:
        return None
    total: int | None = None
    for operand in _counted(operands, floor):
        width = evaluate_capacity(operand, widths, constants, floor, depth + 1)
        if width is None:
            return None
        total = width if total is None else total + width
    return total


def _is_named_constant(shape: ExprShape, constants: ConstantOf) -> bool:
    return isinstance(shape, Leaf) and shape.is_name and constants(shape) is not None


def _bitwise(shape: BinaryShape, widths: LeafLookup, constants: ConstantOf, floor: bool, depth: int) -> int | None:
    if depth >= MAX_SHAPE_DEPTH:
        return None
    # a constant operand adapts to the other operand and to the target, so its declared width does not bound the result
    if _is_named_constant(shape.left, constants) or _is_named_constant(shape.right, constants):
        return None
    left = evaluate_capacity(shape.left, widths, constants, floor, depth + 1)
    right = evaluate_capacity(shape.right, widths, constants, floor, depth + 1)
    return None if left is None or right is None else max(left, right)
