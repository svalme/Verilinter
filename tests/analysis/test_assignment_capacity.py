"""The arithmetic capacity of a shape, the width of a plain transfer, and the site that keeps a shape without signedness casts."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.analysis.assignments.width_sites import WidthSiteFamily
from src.pkg.analysis.transfers.width_capacity import evaluate_capacity, evaluate_simple_width
from src.pkg.analysis.expressions.width_shapes.model import (
    BinaryShape,
    BinaryShapeOp,
    ConditionalShape,
    Leaf,
    UnaryShape,
    UnaryShapeOp,
    WidthlessLiteral,
)
from tests.support.width_site_helpers import sites_of, write


def _leaf(name: str) -> Leaf:
    return Leaf("f.sv", (ord(name), ord(name) + 1), True)


A, B, C, K = _leaf("a"), _leaf("b"), _leaf("c"), _leaf("k")
WIDTHS = {A: 8, B: 4, C: 3, K: 32}
CONSTANTS = {K: 2}


def _widths(leaf: Leaf):
    return (WIDTHS[leaf], False) if leaf in WIDTHS else None


def _constants(leaf: Leaf):
    return CONSTANTS.get(leaf)


def _cap(shape, floor: bool = False):
    return evaluate_capacity(shape, _widths, _constants, floor)


def _op(op: BinaryShapeOp, left, right) -> BinaryShape:
    return BinaryShape(op, left, right)


def test_a_sum_takes_the_widest_operand_and_a_product_the_sum_of_the_widths() -> None:
    assert _cap(_op(BinaryShapeOp.ADD, A, B)) == 8
    assert _cap(_op(BinaryShapeOp.MUL, A, B)) == 12


def test_a_chain_mixes_sums_and_differences_as_one_list_of_operands() -> None:
    assert _cap(_op(BinaryShapeOp.ADD, _op(BinaryShapeOp.SUB, B, C), A)) == 8


def test_a_product_nested_in_a_sum_gives_its_capacity() -> None:
    assert _cap(_op(BinaryShapeOp.ADD, A, _op(BinaryShapeOp.MUL, B, C))) == 8
    assert _cap(_op(BinaryShapeOp.ADD, B, _op(BinaryShapeOp.MUL, A, B))) == 12


def test_a_conditional_takes_the_widest_branch_and_chains_on_the_else_side() -> None:
    assert _cap(ConditionalShape(B, _op(BinaryShapeOp.MUL, B, C))) == 7
    assert _cap(ConditionalShape(B, ConditionalShape(A, C))) == 8


def test_a_bitwise_operator_takes_the_widest_operand() -> None:
    assert _cap(_op(BinaryShapeOp.BIT_AND, A, B)) == 8
    assert _cap(UnaryShape(UnaryShapeOp.BIT_NOT, A)) == 8


def test_a_named_constant_adds_the_bits_of_its_value_not_of_its_type() -> None:
    assert _cap(K) == 2
    assert _cap(_op(BinaryShapeOp.MUL, B, K)) == 6


def test_a_bitwise_operator_with_a_named_constant_is_unknown() -> None:
    assert _cap(_op(BinaryShapeOp.BIT_AND, A, K)) is None
    assert _cap(_op(BinaryShapeOp.BIT_AND, K, A)) is None


def test_an_unsized_literal_makes_the_capacity_unknown_unless_it_is_a_floor() -> None:
    shape = _op(BinaryShapeOp.ADD, A, WidthlessLiteral(1, True))
    assert _cap(shape) is None
    assert _cap(shape, floor=True) == 8


def test_a_floor_does_not_look_through_a_bitwise_operator() -> None:
    assert _cap(_op(BinaryShapeOp.BIT_AND, A, WidthlessLiteral(1, True)), floor=True) is None


def test_only_unsized_literals_have_no_floor() -> None:
    assert _cap(_op(BinaryShapeOp.ADD, WidthlessLiteral(1, True), WidthlessLiteral(2, True)), floor=True) is None


def test_an_unknown_leaf_makes_the_capacity_unknown() -> None:
    assert _cap(_op(BinaryShapeOp.ADD, A, _leaf("z"))) is None


def test_a_shift_is_one_operand_with_the_width_of_its_shifted_operand() -> None:
    assert _cap(_op(BinaryShapeOp.ADD, C, _op(BinaryShapeOp.SHIFT_LEFT, A, B))) == 8


@pytest.mark.parametrize(
    ("shape", "expected"),
    [
        (A, 8),
        (_op(BinaryShapeOp.SHIFT_RIGHT, A, B), 8),
        (ConditionalShape(A, B), 8),
        (_op(BinaryShapeOp.ADD, A, B), None),
        (_op(BinaryShapeOp.MUL, A, B), None),
        (_op(BinaryShapeOp.BIT_AND, A, B), None),
        (UnaryShape(UnaryShapeOp.BIT_NOT, A), None),
        (WidthlessLiteral(1, True), None),
        (ConditionalShape(A, WidthlessLiteral(1, True)), None),
    ],
)
def test_the_width_of_a_plain_transfer_is_known_only_for_a_plain_operand(shape, expected) -> None:
    assert evaluate_simple_width(shape, _widths) == expected


CASTS = """module m;
  logic [3:0] a, b; logic [3:0] o1, o2, o3;
  assign o1 = a * b;
  assign o2 = $signed(a * b);
  assign o3 = unsigned'(a) + 1;
endmodule
"""


def test_a_site_keeps_the_shape_without_signedness_casts_only_when_the_right_side_holds_one(tmp_path: Path) -> None:
    plain, cast, inner = sites_of(write(tmp_path, "casts.sv", CASTS))
    assert not plain.capacity_differs and plain.capacity_rhs is None and plain.capacity_shape == plain.rhs
    assert cast.capacity_differs and isinstance(cast.capacity_shape, BinaryShape) and cast.capacity_shape.op is BinaryShapeOp.MUL
    assert isinstance(cast.rhs, Leaf)  # the language sizes the cast as one operand
    assert inner.capacity_differs and isinstance(inner.capacity_shape, BinaryShape)
    assert isinstance(inner.capacity_shape.left, Leaf) and inner.capacity_shape.left != inner.rhs.left


def test_a_site_with_a_cast_survives_its_stored_form(tmp_path: Path) -> None:
    from src.pkg.analysis.assignments.width_sites import AssignmentWidthSite

    for site in sites_of(write(tmp_path, "casts.sv", CASTS)):
        assert AssignmentWidthSite.from_payload(site.to_payload()) == site


def _reporting_lines(text: str) -> list[int]:
    from src.pkg.parser.parse import parse_text
    from src.pkg.pipeline.stage2 import judge_text_assignments
    from src.pkg.rules.width_and_signedness.assignment_stage2 import AssignmentRule
    from src.pkg.pipeline.workers import lint_single_tree

    text = text.strip() + "\n"
    result = lint_single_tree("case.sv", parse_text(text, name="case.sv"), site_families={WidthSiteFamily.ASSIGNMENT})
    outcomes = judge_text_assignments({"case.sv": text}, [result]).outcomes_of(WidthSiteFamily.ASSIGNMENT)
    return sorted(o.site.position.line for o in outcomes if o.failing(AssignmentRule.ARITHMETIC_TRUNCATION))


def _module(*statements: str, target: str = "[3:0]") -> str:
    body = "\n".join(f"  {s}" for s in statements)
    return f"module m;\n  logic [3:0] a, b; logic [7:0] w; logic {target} o;\n{body}\nendmodule"


def test_the_capacity_of_a_product_is_judged_against_the_target() -> None:
    assert _reporting_lines(_module("assign o = a * b;", target="[6:0]")) == [3]
    assert _reporting_lines(_module("assign o = a * b;", target="[7:0]")) == []


def test_a_plain_signal_wider_than_the_target_is_an_ordinary_transfer() -> None:
    assert _reporting_lines(_module("assign o = w;")) == []
    assert _reporting_lines(_module("assign o = w + a;")) == [3]


def test_a_signedness_cast_around_a_product_keeps_the_capacity_of_the_product() -> None:
    assert _reporting_lines(_module("assign o = $signed(a * b);", target="[6:0]")) == [3]
    assert _reporting_lines(_module("assign o = $signed(a * b);", target="[7:0]")) == []


def test_a_compound_assignment_is_not_judged() -> None:
    assert _reporting_lines(_module("always_comb o += w + a;")) == []


def test_an_unsized_literal_is_a_floor_for_the_capacity() -> None:
    assert _reporting_lines(_module("assign o = w + 1;")) == [3]
    assert _reporting_lines(_module("assign o = a + 1;")) == []


def test_each_instance_is_judged_on_its_own_width() -> None:
    text = """module child #(parameter int W = 4) (input logic [W-1:0] x, input logic [W-1:0] y, output logic [5:0] o);
  assign o = x * y;
endmodule
module top;
  logic [3:0] p, q; logic [5:0] r1, r2;
  child #(.W(3)) u_small (.x(p[2:0]), .y(q[2:0]), .o(r1));
  child #(.W(4)) u_large (.x(p), .y(q), .o(r2));
endmodule"""
    from src.pkg.parser.parse import parse_text
    from src.pkg.pipeline.stage2 import judge_text_assignments
    from src.pkg.rules.width_and_signedness.assignment_stage2 import AssignmentRule
    from src.pkg.pipeline.workers import lint_single_tree

    result = lint_single_tree("case.sv", parse_text(text + "\n", name="case.sv"), site_families={WidthSiteFamily.ASSIGNMENT})
    (outcome,) = [o for o in judge_text_assignments({"case.sv": text + "\n"}, [result]).outcomes_of(WidthSiteFamily.ASSIGNMENT) if o.site.position.line == 2]
    failing = outcome.failing(AssignmentRule.ARITHMETIC_TRUNCATION)
    assert [dict(v.params) for v in failing] == [{"W": "4"}]


def test_a_floor_reaches_a_sum_nested_in_a_bitwise_operand() -> None:
    nested = _op(BinaryShapeOp.ADD, A, WidthlessLiteral(1, True))
    assert _cap(_op(BinaryShapeOp.BIT_AND, nested, B), floor=True) == 8
    assert _cap(_op(BinaryShapeOp.BIT_AND, nested, B)) is None
