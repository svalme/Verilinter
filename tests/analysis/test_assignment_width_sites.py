"""Stage 1 emission of assignment width-check sites: which constructs give a site, what a site holds, and how it is stored."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from src.pkg.analysis.assignments.width_sites import WidthSiteFamily
from src.pkg.analysis.assignments.width_sites import AssignmentWidthSite
from src.pkg.analysis.expressions.width_shapes.builder import build_shape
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
from src.pkg.parser.parse import parse_file
from src.pkg.semantic.models.assignment_record import AssignmentKind
from src.pkg.pipeline.workers import lint_single_tree, worker_result_from_payload
from tests.support.width_site_helpers import leaves_of, sites_of, write

KINDS = """module m;
  logic [7:0] a; logic [3:0] b; logic [3:0] c, d, e;
  logic [3:0] init = b;
  assign c = a + b;
  always_comb d = a;
  always_ff @(posedge b[0]) e <= a;
  always_comb begin d += b; end
endmodule
"""


def _by_kind(sites: list[AssignmentWidthSite]) -> dict[AssignmentKind, AssignmentWidthSite]:
    return {site.kind: site for site in sites}


def test_every_assignment_kind_gives_one_site(tmp_path: Path) -> None:
    sites = sites_of(write(tmp_path, "kinds.sv", KINDS))
    assert sorted(site.kind for site in sites) == sorted(
        [
            AssignmentKind.INITIALIZER,
            AssignmentKind.CONTINUOUS,
            AssignmentKind.BLOCKING,
            AssignmentKind.NONBLOCKING,
            AssignmentKind.COMPOUND,
        ]
    )


def test_a_continuous_assignment_keeps_the_shape_of_each_side(tmp_path: Path) -> None:
    site = _by_kind(sites_of(write(tmp_path, "kinds.sv", KINDS)))[AssignmentKind.CONTINUOUS]
    assert isinstance(site.lhs, Leaf) and site.lhs.is_name
    assert isinstance(site.rhs, BinaryShape) and site.rhs.op is BinaryShapeOp.ADD
    assert all(isinstance(side, Leaf) and side.is_name for side in (site.rhs.left, site.rhs.right))


def test_an_initializer_names_the_declared_variable_as_its_left_side(tmp_path: Path) -> None:
    path = write(tmp_path, "kinds.sv", KINDS)
    site = _by_kind(sites_of(path))[AssignmentKind.INITIALIZER]
    text = path.read_text(encoding="utf-8")
    assert isinstance(site.lhs, Leaf)
    assert text[site.lhs.span[0] : site.lhs.span[1]] == "init"
    assert site.lhs.is_name


def test_sites_are_in_source_order(tmp_path: Path) -> None:
    sites = sites_of(write(tmp_path, "kinds.sv", KINDS))
    offsets = [site.position.offset for site in sites]
    assert offsets == sorted(offsets)


def test_no_site_is_recorded_unless_a_rule_needs_widths(tmp_path: Path) -> None:
    assert sites_of(write(tmp_path, "kinds.sv", KINDS), collect=False) == []


def _shape_of(tmp_path: Path, rhs: str):
    text = f"module m;\n  logic [7:0] a, b; logic [3:0] c; logic s;\n  assign c = {rhs};\nendmodule\n"
    (site,) = sites_of(write(tmp_path, "shape.sv", text))
    return site.rhs


def test_parentheses_are_removed(tmp_path: Path) -> None:
    assert isinstance(_shape_of(tmp_path, "((a))"), Leaf)


def test_an_unsized_literal_has_no_leaf_and_keeps_its_number_and_sign(tmp_path: Path) -> None:
    assert _shape_of(tmp_path, "5") == WidthlessLiteral(5, True)
    assert _shape_of(tmp_path, "'0") == WidthlessLiteral(None, False)
    assert _shape_of(tmp_path, "-5") == UnaryShape(UnaryShapeOp.MINUS, WidthlessLiteral(5, True))


def test_a_sized_literal_a_select_a_concatenation_a_cast_and_a_call_are_one_leaf_each(tmp_path: Path) -> None:
    for rhs in ("4'hF", "a[3:0]", "{a[1:0], b[1:0]}", "4'(a)", "signed'(a)", "$clog2(a)", "{2{b[1:0]}}"):
        shape = _shape_of(tmp_path, rhs)
        assert isinstance(shape, Leaf), rhs
        assert not shape.is_name, rhs


def test_a_comparison_a_reduction_and_a_logical_not_are_one_leaf_each(tmp_path: Path) -> None:
    for rhs in ("a == b", "&a", "!s", "a && b"):
        assert isinstance(_shape_of(tmp_path, rhs), Leaf), rhs


def test_a_conditional_keeps_both_arms_and_drops_the_condition(tmp_path: Path) -> None:
    shape = _shape_of(tmp_path, "s ? a : 0")
    assert isinstance(shape, ConditionalShape)
    assert isinstance(shape.then, Leaf) and shape.otherwise == WidthlessLiteral(0, True)


def test_every_context_sized_operator_gives_a_node(tmp_path: Path) -> None:
    operators = {
        "+": BinaryShapeOp.ADD, "-": BinaryShapeOp.SUB, "*": BinaryShapeOp.MUL, "/": BinaryShapeOp.DIV,
        "%": BinaryShapeOp.MOD, "&": BinaryShapeOp.BIT_AND, "|": BinaryShapeOp.BIT_OR, "^": BinaryShapeOp.BIT_XOR,
        "~^": BinaryShapeOp.BIT_XNOR, "^~": BinaryShapeOp.BIT_XNOR, "**": BinaryShapeOp.POWER,
        "<<": BinaryShapeOp.SHIFT_LEFT, ">>": BinaryShapeOp.SHIFT_RIGHT,
        "<<<": BinaryShapeOp.ARITHMETIC_SHIFT_LEFT, ">>>": BinaryShapeOp.ARITHMETIC_SHIFT_RIGHT,
    }
    for text, op in operators.items():
        shape = _shape_of(tmp_path, f"a {text} b")
        assert isinstance(shape, BinaryShape) and shape.op is op, text
    for text, op in {"~": UnaryShapeOp.BIT_NOT, "+": UnaryShapeOp.PLUS, "-": UnaryShapeOp.MINUS}.items():
        shape = _shape_of(tmp_path, f"{text}a")
        assert isinstance(shape, UnaryShape) and shape.op is op, text


def test_the_flags_a_rule_reads_are_recorded(tmp_path: Path) -> None:
    text = (
        "module m;\n  logic [7:0] a; logic signed [3:0] c; logic [3:0] d;\n"
        "  assign c = signed'(a);\n  assign d = a;\nendmodule\n"
    )
    cast, plain = sites_of(write(tmp_path, "flags.sv", text))
    assert cast.has_explicit_signedness_cast and not plain.has_explicit_signedness_cast


def test_an_assignment_in_a_generate_branch_the_defaults_switch_off_still_gives_a_site(tmp_path: Path) -> None:
    text = (
        "module m #(parameter int ON = 0);\n  logic [7:0] a; logic [3:0] c, d;\n"
        "  if (ON) begin : g_on assign c = a; end\n  else begin : g_off assign d = a; end\nendmodule\n"
    )
    assert len(sites_of(write(tmp_path, "gen.sv", text))) == 2


def test_a_chain_nested_past_the_limit_has_no_shape(tmp_path: Path) -> None:
    terms = " + ".join(["a"] * (MAX_SHAPE_DEPTH + 10))
    assert _shape_of(tmp_path, terms) is None
    assert isinstance(_shape_of(tmp_path, " + ".join(["a"] * 20)), BinaryShape)


def test_a_site_with_an_unknown_side_is_still_recorded(tmp_path: Path) -> None:
    terms = " + ".join(["a"] * (MAX_SHAPE_DEPTH + 10))
    text = f"module m;\n  logic [7:0] a; logic [3:0] c;\n  assign c = {terms};\nendmodule\n"
    (site,) = sites_of(write(tmp_path, "deep.sv", text))
    assert site.rhs is None and isinstance(site.lhs, Leaf)


def test_sites_survive_the_stored_form_of_a_worker_result(tmp_path: Path) -> None:
    path = write(tmp_path, "kinds.sv", KINDS)
    tree = parse_file(path)
    result = lint_single_tree(str(path), tree, site_families={WidthSiteFamily.ASSIGNMENT})
    stored = json.loads(json.dumps(asdict(result), default=str))
    assert worker_result_from_payload(stored).width_sites == result.width_sites
    assert [AssignmentWidthSite.from_payload(p) for p in stored["width_sites"]] == sites_of(path)


def test_an_older_stored_result_without_sites_loads_with_none(tmp_path: Path) -> None:
    assert worker_result_from_payload({"diagnostics": []}).width_sites == []


def test_emission_does_not_depend_on_the_walk_of_other_files(tmp_path: Path) -> None:
    path = write(tmp_path, "kinds.sv", KINDS)
    assert sites_of(path) == sites_of(path)
    write(tmp_path, "other.sv", "module other; endmodule\n")
    assert sites_of(path) == sites_of(path)


def test_build_shape_of_nothing_is_unknown() -> None:
    assert build_shape(None, None) is None  # type: ignore[arg-type]


def test_every_leaf_of_a_site_names_the_file_it_is_in(tmp_path: Path) -> None:
    path = write(tmp_path, "kinds.sv", KINDS)
    for site in sites_of(path):
        for leaf in leaves_of(site.lhs) + leaves_of(site.rhs):
            assert leaf.path.endswith("kinds.sv")
