"""The constant value of a shape: computed from the constants of its leaves, never guessed."""
from __future__ import annotations

import pytest

from src.pkg.analysis.expressions.width_shapes.constants import is_non_negative_constant, shape_constant
from src.pkg.analysis.expressions.width_shapes.model import (
    MAX_SHAPE_DEPTH,
    BinaryShape,
    BinaryShapeOp,
    ConditionalShape,
    Leaf,
    UnaryShape,
    UnaryShapeOp,
    WidthlessLiteral,
)

X = Leaf("f.sv", (1, 2), True)


def lit(value: int) -> WidthlessLiteral:
    return WidthlessLiteral(value, True)


def binary(op: BinaryShapeOp, left, right) -> BinaryShape:
    return BinaryShape(op, left, right)


def nothing(_leaf: Leaf) -> int | None:
    return None


@pytest.mark.parametrize(
    ("op", "left", "right", "expected"),
    [
        (BinaryShapeOp.ADD, 3, 4, 7),
        (BinaryShapeOp.SUB, 3, 4, -1),
        (BinaryShapeOp.MUL, 3, 4, 12),
        (BinaryShapeOp.DIV, 7, 2, 3),
        (BinaryShapeOp.DIV, -7, 2, -3),
        (BinaryShapeOp.MOD, 7, 3, 1),
        (BinaryShapeOp.MOD, -7, 3, -1),
        (BinaryShapeOp.POWER, 2, 10, 1024),
        (BinaryShapeOp.SHIFT_LEFT, 1, 4, 16),
        (BinaryShapeOp.SHIFT_RIGHT, 16, 2, 4),
        (BinaryShapeOp.DIV, 1, 0, None),
        (BinaryShapeOp.MOD, 1, 0, None),
        (BinaryShapeOp.POWER, 2, -1, None),
        (BinaryShapeOp.POWER, 2, 100000, None),
        (BinaryShapeOp.SHIFT_LEFT, 1, 100000, None),
        (BinaryShapeOp.BIT_AND, 3, 1, None),
    ],
)
def test_operators_over_constants(op, left, right, expected) -> None:
    assert shape_constant(binary(op, lit(left), lit(right)), nothing) == expected


def test_a_leaf_is_constant_only_when_the_instance_says_so() -> None:
    assert shape_constant(X, lambda leaf: 6) == 6
    assert shape_constant(X, nothing) is None
    assert shape_constant(binary(BinaryShapeOp.ADD, X, lit(1)), nothing) is None


def test_unary_operators() -> None:
    assert shape_constant(UnaryShape(UnaryShapeOp.MINUS, lit(5)), nothing) == -5
    assert shape_constant(UnaryShape(UnaryShapeOp.PLUS, lit(5)), nothing) == 5
    assert shape_constant(UnaryShape(UnaryShapeOp.BIT_NOT, lit(0)), nothing) is None


def test_a_conditional_has_no_one_value_but_may_be_non_negative_throughout() -> None:
    shape = ConditionalShape(lit(8), lit(9))
    assert shape_constant(shape, nothing) is None
    assert is_non_negative_constant(shape, nothing)
    assert not is_non_negative_constant(ConditionalShape(lit(8), lit(-1)), nothing)
    assert not is_non_negative_constant(ConditionalShape(lit(8), X), nothing)
    assert is_non_negative_constant(ConditionalShape(ConditionalShape(lit(1), lit(2)), lit(3)), nothing)


def test_zero_is_non_negative_and_a_shape_nested_too_deep_is_not_a_constant() -> None:
    assert is_non_negative_constant(lit(0), nothing)
    deep = lit(1)
    for _ in range(MAX_SHAPE_DEPTH + 5):
        deep = UnaryShape(UnaryShapeOp.PLUS, deep)
    assert shape_constant(deep, nothing) is None
    assert not is_non_negative_constant(deep, nothing)
    deep_conditional = lit(1)
    for _ in range(MAX_SHAPE_DEPTH + 5):
        deep_conditional = ConditionalShape(deep_conditional, lit(1))
    assert not is_non_negative_constant(deep_conditional, nothing)
