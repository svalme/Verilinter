"""Unit tests for `classify_assignment_style` and `classify_block_kind` boundary shapes."""
from __future__ import annotations

import pyslang as sl
import pytest

from src.pkg.classifiers.assignment_style import AssignmentStyle
from src.pkg.semantic.driver_kind import DriverKind
from src.pkg.classifiers.assignment_style import classify_assignment_style
from src.pkg.classifiers.block_kind import classify_block_kind
from src.pkg.parser.syntax_kinds import ASSIGNMENT_KINDS
from src.pkg.classifiers.classification import Classification, Statedness


def _extract_assignments(code: str) -> list[sl.SyntaxNode]:
    src = code if "module " in code else f"module m; logic a, b, c; initial begin {code} end endmodule"
    tree = sl.SyntaxTree.fromText(src)
    found = []

    def walk(node: sl.SyntaxNode) -> None:
        if getattr(node, "kind", None) in ASSIGNMENT_KINDS:
            found.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return found


def _extract_driver_blocks(code: str) -> list[sl.SyntaxNode]:
    src = code if "module " in code else f"module m; logic clk, a, b, en, d, q; {code} endmodule"
    tree = sl.SyntaxTree.fromText(src)
    found = []

    def walk(node: sl.SyntaxNode) -> None:
        kind_name = getattr(getattr(node, "kind", None), "name", "")
        if "Block" in kind_name or kind_name == "ContinuousAssign":
            # Exclude nested statement blocks such as begin...end or fork...join
            if kind_name not in ("SequentialBlockStatement", "ParallelBlockStatement"):
                found.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return found


@pytest.mark.parametrize(
    ("stmt", "expected_style"),
    [
        ("a = b;", AssignmentStyle.BLOCKING),
        ("a <= b;", AssignmentStyle.NONBLOCKING),
        ("a += b;", AssignmentStyle.BLOCKING),
        ("a -= b;", AssignmentStyle.BLOCKING),
        ("a *= b;", AssignmentStyle.BLOCKING),
        ("a /= b;", AssignmentStyle.BLOCKING),
        ("a %= b;", AssignmentStyle.BLOCKING),
        ("a &= b;", AssignmentStyle.BLOCKING),
        ("a |= b;", AssignmentStyle.BLOCKING),
        ("a ^= b;", AssignmentStyle.BLOCKING),
    ],
    ids=[
        "blocking_simple",
        "nonblocking_simple",
        "compound_add",
        "compound_sub",
        "compound_mul",
        "compound_div",
        "compound_mod",
        "compound_and",
        "compound_or",
        "compound_xor",
    ],
)
def test_assignment_style_procedural_assignments(stmt: str, expected_style: str) -> None:
    """Procedural assignments state blocking or nonblocking style based on their operator."""
    assignments = _extract_assignments(stmt)
    assert len(assignments) == 1
    result = classify_assignment_style(assignments[0])

    assert result.status is Statedness.STATED
    assert result.value == expected_style


@pytest.mark.parametrize(
    ("code", "target_assign_idx"),
    [
        (
            "module m; initial begin int i; for (i = 0; i < 8; i = i + 1) begin logic a, b; a = b; end end endmodule",
            0,
        ),
        (
            "module m; initial begin int i; for (i = 0; i < 8; i = i + 1) begin logic a, b; a = b; end end endmodule",
            1,
        ),
        (
            "module m; genvar i; for (i = 0; i < 4; i = i + 1) begin : gen_loop initial begin logic a, b; a = b; end end endmodule",
            0,
        ),
    ],
    ids=["for_loop_header_init", "for_loop_header_step", "generate_loop_header_step"],
)
def test_assignment_style_loop_headers_are_silent(code: str, target_assign_idx: int) -> None:
    """Assignments in loop headers control iteration count and state no assignment style."""
    assignments = _extract_assignments(code)
    result = classify_assignment_style(assignments[target_assign_idx])

    assert result.status is Statedness.SILENT
    assert result.value is None
    assert not result.is_stated


def test_assignment_style_continuous_assign_and_non_assignments_are_silent() -> None:
    """Continuous assignments and non-assignment nodes state no procedural assignment style."""
    code = "module m; logic a, b; assign a = b; initial if (a) b = 0; endmodule"
    tree = sl.SyntaxTree.fromText(code)

    # 1. Assignment node inside continuous assign
    assignments = _extract_assignments(code)
    # assignments[0] is `a = b` inside continuous assign, assignments[1] is `b = 0` in initial
    cont_assign_expr = assignments[0]
    assert classify_assignment_style(cont_assign_expr).status is Statedness.SILENT

    # 2. Non-assignment node (the if-statement)
    found_if = []

    def walk(node: sl.SyntaxNode) -> None:
        if getattr(node, "kind", None) == sl.SyntaxKind.ConditionalStatement:
            found_if.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    assert len(found_if) == 1
    assert classify_assignment_style(found_if[0]).status is Statedness.SILENT


@pytest.mark.parametrize(
    ("snippet", "expected_kind"),
    [
        ("assign a = b;", DriverKind.CONTINUOUS),
        ("assign a = en ? d : 1'bz;", DriverKind.TRISTATE_CONTINUOUS),
        ("assign a = en ? 1'bz : d;", DriverKind.TRISTATE_CONTINUOUS),
        ("initial begin a = b; end", DriverKind.INITIAL),
        ("always_ff @(posedge clk) q <= d;", DriverKind.SEQUENTIAL),
        ("always_comb begin a = b; end", DriverKind.COMBINATIONAL),
        ("always_latch if (en) q <= d;", DriverKind.ALWAYS),
    ],
    ids=[
        "continuous_assign",
        "tristate_continuous_assign",
        "reversed_tristate_continuous_assign",
        "initial_block",
        "always_ff_block",
        "always_comb_block",
        "always_latch_block",
    ],
)
def test_block_kind_keyword_stated(snippet: str, expected_kind: str) -> None:
    """Blocks with explicit keywords state their driver kind directly."""
    blocks = _extract_driver_blocks(snippet)
    assert len(blocks) == 1
    result = classify_block_kind(blocks[0])

    assert result.status is Statedness.STATED
    assert result.value == expected_kind


@pytest.mark.parametrize(
    ("snippet", "expected_kind"),
    [
        ("always @(posedge clk) q <= d;", DriverKind.SEQUENTIAL),
        ("always @(negedge clk) q <= d;", DriverKind.SEQUENTIAL),
        ("always @(edge clk) q <= d;", DriverKind.SEQUENTIAL),
        ("always @(a or b) q = a & b;", DriverKind.COMBINATIONAL),
        ("always @* q = a & b;", DriverKind.COMBINATIONAL),
    ],
    ids=[
        "always_posedge_edge",
        "always_negedge_edge",
        "always_edge_keyword",
        "always_level_sensitive",
        "always_star_wildcard",
    ],
)
def test_block_kind_plain_always_implied(snippet: str, expected_kind: str) -> None:
    """A plain always block with a sensitivity list implies its kind from its event list."""
    blocks = _extract_driver_blocks(snippet)
    assert len(blocks) == 1
    result = classify_block_kind(blocks[0])

    assert result.status is Statedness.IMPLIED
    assert result.value == expected_kind


@pytest.mark.parametrize(
    "snippet",
    [
        "always #5 clk = ~clk;",
        "always a = b;",
        "final a = b;",
    ],
    ids=["always_delay_control", "always_no_timing_control", "final_block"],
)
def test_block_kind_timing_control_and_unsupported_blocks_are_silent(snippet: str) -> None:
    """Plain always without sensitivity lists and unsupported blocks state no block kind."""
    blocks = _extract_driver_blocks(snippet)
    assert len(blocks) == 1
    result = classify_block_kind(blocks[0])

    assert result.status is Statedness.SILENT
    assert result.value is None
    assert not result.is_stated
