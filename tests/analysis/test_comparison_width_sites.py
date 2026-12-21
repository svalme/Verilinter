"""Stage 1 emission of comparison width-check sites: which constructs give a site, what a site holds, and how it is stored."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import pytest

from src.pkg.analysis.assignments.width_sites import WidthSiteFamily
from src.pkg.analysis.comparisons.comparison_sites import ComparisonOperator, ComparisonWidthSite
from src.pkg.analysis.expressions.width_shapes.model import BinaryShape, BinaryShapeOp, Leaf, UnaryShape, WidthlessLiteral
from src.pkg.parser.parse import parse_file
from src.pkg.vocabulary.expressions.operand_kind import OperandKind
from src.pkg.pipeline.workers import lint_single_tree, worker_result_from_payload
from tests.support.width_site_helpers import comparison_sites_of, sites_of, write

DECLARATIONS = """  localparam P = 3;
  parameter Q = 5;
  typedef enum logic [1:0] {E0, E1} e_t;
  logic [3:0] r; logic signed [3:0] s; logic [7:0] w;
  logic f;
"""


def _site(tmp_path: Path, condition: str) -> ComparisonWidthSite:
    text = f"module m;\n{DECLARATIONS}  assign f = {condition};\nendmodule\n"
    (site,) = comparison_sites_of(write(tmp_path, "c.sv", text))
    return site


@pytest.mark.parametrize(
    ("text", "operator"),
    [
        ("r == w", ComparisonOperator.EQUAL),
        ("r != w", ComparisonOperator.NOT_EQUAL),
        ("r === w", ComparisonOperator.CASE_EQUAL),
        ("r !== w", ComparisonOperator.CASE_NOT_EQUAL),
        ("r ==? w", ComparisonOperator.WILDCARD_EQUAL),
        ("r !=? w", ComparisonOperator.WILDCARD_NOT_EQUAL),
        ("r < w", ComparisonOperator.LESS),
        ("r <= w", ComparisonOperator.LESS_EQUAL),
        ("r > w", ComparisonOperator.GREATER),
        ("r >= w", ComparisonOperator.GREATER_EQUAL),
    ],
)
def test_every_comparison_operator_gives_one_site(tmp_path: Path, text: str, operator: ComparisonOperator) -> None:
    site = _site(tmp_path, text)
    assert site.operator is operator
    assert site.operator.is_relational == (operator in {ComparisonOperator.LESS, ComparisonOperator.LESS_EQUAL, ComparisonOperator.GREATER, ComparisonOperator.GREATER_EQUAL})


def test_a_site_keeps_the_shape_of_each_operand(tmp_path: Path) -> None:
    site = _site(tmp_path, "(r + 4'd1) < w")
    assert isinstance(site.left.shape, BinaryShape) and site.left.shape.op is BinaryShapeOp.ADD
    assert isinstance(site.right.shape, Leaf) and site.right.shape.is_name


@pytest.mark.parametrize(
    ("operand", "kind", "value"),
    [
        ("3", OperandKind.LITERAL, 3),
        ("4'd3", OperandKind.LITERAL, 3),
        ("-1", OperandKind.LITERAL, -1),
        ("P", OperandKind.CONSTANT_SYMBOL, None),
        ("E1", OperandKind.CONSTANT_SYMBOL, None),
        ("s", OperandKind.WIDTH_BOUNDED, None),
        ("{r, r}", OperandKind.WIDTH_BOUNDED, None),
        ("(r + s)", OperandKind.COMPUTED, None),
    ],
)
def test_the_kind_and_value_of_the_right_operand(tmp_path: Path, operand: str, kind: OperandKind, value: int | None) -> None:
    site = _site(tmp_path, f"w == {operand}")
    assert (site.right.kind, site.right.value) == (kind, value)


def test_a_negative_literal_is_a_widthless_literal_under_a_minus(tmp_path: Path) -> None:
    site = _site(tmp_path, "s == -1")
    assert isinstance(site.right.shape, UnaryShape) and isinstance(site.right.shape.operand, WidthlessLiteral)


def test_a_localparam_and_an_enum_member_are_fixed_and_an_overridable_parameter_is_not(tmp_path: Path) -> None:
    fixed = {operand: _site(tmp_path, f"w == {operand}").right.is_fixed_constant for operand in ("P", "E1", "Q", "r", "3")}
    assert fixed == {"P": True, "E1": True, "Q": False, "r": False, "3": False}


def test_a_loop_variable_that_only_counts_up_from_a_constant_is_marked(tmp_path: Path) -> None:
    text = """module m;
  logic [7:0] w; logic f;
  always_comb begin
    for (int i = 0; i < 4; i++) f = (w == i);
    for (int j = 3; j >= 0; j--) f = (w == j);
  end
endmodule
"""
    up, down = comparison_sites_of(write(tmp_path, "loop.sv", text))[1::2]
    assert up.right.is_non_negative_loop_variable
    assert not down.right.is_non_negative_loop_variable


def test_the_loop_condition_is_a_comparison_site_too(tmp_path: Path) -> None:
    text = "module m;\n  logic f; logic [7:0] w;\n  always_comb for (int i = 0; i < 4; i++) f = (w == i);\nendmodule\n"
    sites = comparison_sites_of(write(tmp_path, "loop.sv", text))
    assert [site.operator for site in sites] == [ComparisonOperator.LESS, ComparisonOperator.EQUAL]


def test_two_comparisons_that_start_together_are_told_apart_by_the_operator(tmp_path: Path) -> None:
    text = "module m;\n  logic [3:0] a, b, c; logic f;\n  assign f = a < b < c;\nendmodule\n"
    outer, inner = sorted(comparison_sites_of(write(tmp_path, "chain.sv", text)), key=lambda site: -site.operator_offset)
    assert outer.position == inner.position
    assert outer.operator_offset != inner.operator_offset


def test_two_comparisons_one_macro_use_writes_have_different_positions(tmp_path: Path) -> None:
    text = """`define BOTH(x, y) ((x) == 1'b0 || (y) == 1'b0)
module m(input logic a, input logic b, output logic f, output logic g);
  assign f = `BOTH(a, b);
  assign g = `BOTH(b, a);
endmodule
"""
    sites = comparison_sites_of(write(tmp_path, "macro.sv", text))
    assert len(sites) == 4
    assert len({site.position for site in sites}) == 4
    assert all(site.position.origin is not None and site.operator_offset is None for site in sites)


def test_a_site_names_its_module(tmp_path: Path) -> None:
    text = (
        "module first; logic [3:0] a; logic f; assign f = a == 4'd1; endmodule\n"
        "module second; logic [3:0] a; logic f; assign f = a == 4'd1; endmodule\n"
    )
    one, two = comparison_sites_of(write(tmp_path, "two.sv", text))
    assert (one.module.name, two.module.name) == ("first", "second")


def test_sites_are_in_source_order(tmp_path: Path) -> None:
    text = "module m;\n  logic [3:0] a; logic f, g, h;\n  assign f = a == 1; assign g = a > 2;\n  assign h = a != 3;\nendmodule\n"
    offsets = [site.position.offset for site in comparison_sites_of(write(tmp_path, "order.sv", text))]
    assert offsets == sorted(offsets)


def test_a_site_survives_its_stored_form(tmp_path: Path) -> None:
    path = write(tmp_path, "c.sv", f"module m;\n{DECLARATIONS}  assign f = (r + 4'd1) < P;\nendmodule\n")
    result = lint_single_tree(str(path), parse_file(path), site_families={WidthSiteFamily.COMPARISON})
    stored = worker_result_from_payload(json.loads(json.dumps(asdict(result), default=str)))
    (site,) = [ComparisonWidthSite.from_payload(payload) for payload in stored.width_sites]
    (original,) = comparison_sites_of(path)
    assert site == original


def test_no_comparison_site_is_recorded_unless_asked(tmp_path: Path) -> None:
    path = write(tmp_path, "c.sv", f"module m;\n{DECLARATIONS}  assign f = r < w;\nendmodule\n")
    result = lint_single_tree(str(path), parse_file(path), site_families={WidthSiteFamily.ASSIGNMENT})
    assert all(payload["family"] != "comparison" for payload in result.width_sites)


def test_assignment_sites_are_the_same_with_and_without_comparison_sites(tmp_path: Path) -> None:
    path = write(tmp_path, "c.sv", f"module m;\n{DECLARATIONS}  assign f = r < w;\n  logic [3:0] c;\n  assign c = w;\nendmodule\n")
    tree = parse_file(path)
    plain = lint_single_tree(str(path), tree, site_families={WidthSiteFamily.ASSIGNMENT}).width_sites
    both = lint_single_tree(str(path), parse_file(path), site_families={WidthSiteFamily.ASSIGNMENT, WidthSiteFamily.COMPARISON}).width_sites
    assert [payload for payload in both if payload["family"] == "assignment"] == plain
    assert len(sites_of(path)) == 2
