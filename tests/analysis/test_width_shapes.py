"""The recorded expression shape: its plain-data form and how the leaf widths combine."""
from __future__ import annotations

import pytest

from src.pkg.analysis.expressions.width_shapes.evaluation import ShapeWidth, evaluate_shape
from src.pkg.analysis.expressions.width_shapes.model import (
    BinaryShape,
    BinaryShapeOp,
    MAX_SHAPE_DEPTH,
    ConditionalShape,
    Leaf,
    UnaryShape,
    UnaryShapeOp,
    WidthlessLiteral,
    shape_from_payload,
    shape_to_payload,
)

WIDE = Leaf("f.sv", (10, 11), True)
NARROW = Leaf("f.sv", (20, 21), True)


def _lookup(widths: dict[tuple[int, int], tuple[int, bool]]):
    return lambda leaf: widths.get(leaf.span)


def test_every_node_kind_round_trips_through_its_payload() -> None:
    shape = ConditionalShape(
        BinaryShape(BinaryShapeOp.ADD, WIDE, UnaryShape(UnaryShapeOp.MINUS, NARROW)),
        WidthlessLiteral(5, True),
    )
    assert shape_from_payload(shape_to_payload(shape)) == shape


def test_a_macro_written_leaf_keeps_its_call_site_through_the_payload() -> None:
    leaf = Leaf("m.svh", (12, 13), True, call_site=("f.sv", 217))
    assert leaf.expanded
    assert not WIDE.expanded
    assert shape_from_payload(shape_to_payload(leaf)) == leaf


@pytest.mark.parametrize(
    "payload",
    [
        {"kind": "no_such_kind"},
        {"kind": "binary_op", "op": "??", "left": {}, "right": {}},
        {"kind": "leaf", "path": "f.sv", "span": [1], "is_name": True, "call_site": None},
        {},
    ],
)
def test_a_malformed_payload_is_refused(payload: dict) -> None:
    with pytest.raises(ValueError):
        shape_from_payload(payload)


def test_a_binary_operator_takes_the_wider_operand_and_needs_both_signed() -> None:
    lookup = _lookup({(10, 11): (8, True), (20, 21): (4, False)})
    assert evaluate_shape(BinaryShape(BinaryShapeOp.ADD, WIDE, NARROW), lookup) == ShapeWidth(8, False)


def test_a_shift_takes_only_the_left_operand() -> None:
    lookup = _lookup({(10, 11): (4, True), (20, 21): (16, False)})
    assert evaluate_shape(BinaryShape(BinaryShapeOp.SHIFT_LEFT, WIDE, NARROW), lookup) == ShapeWidth(4, True)
    assert evaluate_shape(BinaryShape(BinaryShapeOp.POWER, WIDE, NARROW), lookup) == ShapeWidth(4, True)


def test_a_literal_without_width_does_not_widen_a_sized_operand() -> None:
    lookup = _lookup({(10, 11): (8, False)})
    result = evaluate_shape(BinaryShape(BinaryShapeOp.ADD, WIDE, WidthlessLiteral(1, True)), lookup)
    assert result == ShapeWidth(8, False)


def test_a_conditional_with_a_literal_branch_has_a_lower_bound_and_no_width() -> None:
    lookup = _lookup({(10, 11): (8, False)})
    result = evaluate_shape(ConditionalShape(WIDE, WidthlessLiteral(0, True)), lookup)
    assert result == ShapeWidth(None, False, lower_bound=8)


def test_a_conditional_with_two_sized_branches_takes_the_wider() -> None:
    lookup = _lookup({(10, 11): (8, False), (20, 21): (12, False)})
    assert evaluate_shape(ConditionalShape(WIDE, NARROW), lookup) == ShapeWidth(12, False)


def test_a_negated_literal_keeps_its_number_with_the_sign_flipped() -> None:
    result = evaluate_shape(UnaryShape(UnaryShapeOp.MINUS, WidthlessLiteral(5, True)), _lookup({}))
    assert result == ShapeWidth(None, True, value=-5)


def test_an_unknown_leaf_makes_every_enclosing_result_unknown() -> None:
    lookup = _lookup({(10, 11): (8, False)})
    assert evaluate_shape(NARROW, lookup) is None
    assert evaluate_shape(BinaryShape(BinaryShapeOp.ADD, WIDE, NARROW), lookup) is None
    assert evaluate_shape(ConditionalShape(WIDE, NARROW), lookup) is None
    assert evaluate_shape(UnaryShape(UnaryShapeOp.BIT_NOT, NARROW), lookup) is None


def _nested(depth: int):
    shape = WIDE
    for _ in range(depth):
        shape = UnaryShape(UnaryShapeOp.PLUS, shape)
    return shape


def test_a_shape_nested_past_the_limit_is_unknown_and_its_payload_is_refused() -> None:
    lookup = _lookup({(10, 11): (8, False)})
    assert evaluate_shape(_nested(10), lookup) == ShapeWidth(8, False)
    too_deep = _nested(MAX_SHAPE_DEPTH + 1)
    assert evaluate_shape(too_deep, lookup) is None
    with pytest.raises(ValueError):
        shape_to_payload(too_deep)
    payload = {"kind": "leaf", "path": "f.sv", "span": [1, 2], "is_name": True, "call_site": None}
    for _ in range(MAX_SHAPE_DEPTH + 1):
        payload = {"kind": "unary_op", "op": "+", "operand": payload}
    with pytest.raises(ValueError):
        shape_from_payload(payload)


def test_an_operand_with_a_floor_widens_the_result_of_an_operator() -> None:
    lookup = _lookup({(10, 11): (36, False), (20, 21): (32, False)})
    unsized_arm = ConditionalShape(WIDE, WidthlessLiteral(0, True))  # no width of its own, at least 36 bits
    result = evaluate_shape(BinaryShape(BinaryShapeOp.BIT_OR, unsized_arm, NARROW), lookup)
    assert result == ShapeWidth(36, False)


def test_a_floor_passes_through_an_operator_and_a_conditional() -> None:
    lookup = _lookup({(10, 11): (36, False)})
    unsized_arm = ConditionalShape(WIDE, WidthlessLiteral(0, True))
    through_operator = evaluate_shape(BinaryShape(BinaryShapeOp.BIT_OR, unsized_arm, WidthlessLiteral(1, True)), lookup)
    assert through_operator == ShapeWidth(None, False, lower_bound=36)
    nested = evaluate_shape(ConditionalShape(unsized_arm, WidthlessLiteral(2, True)), lookup)
    assert nested == ShapeWidth(None, False, lower_bound=36)
