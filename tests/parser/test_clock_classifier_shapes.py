"""Unit tests for `classify_clock` boundary shapes and agreed SystemVerilog patterns."""
from __future__ import annotations

import pyslang as sl
import pytest

from src.pkg.parser._syntax_queries.classifiers.clock import classify_clock
from src.pkg.semantic.classification import Classification, Statedness


def _classify(code_or_block: str) -> Classification[str]:
    if "module " in code_or_block:
        src = code_or_block
    else:
        src = (
            f"module m(input logic [3:0] clks, input logic clk, rst, rst_n, en, ready, a, b, d, output logic q); "
            f"{code_or_block} "
            f"endmodule"
        )
    tree = sl.SyntaxTree.fromText(src)
    found = []

    def walk(node: sl.SyntaxNode) -> None:
        if node.kind.name in ("AlwaysBlock", "AlwaysFFBlock", "AlwaysCombBlock", "AlwaysLatchBlock", "InitialBlock"):
            found.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    assert found, f"No procedural block found in:\n{src}"
    return classify_clock(found[0])


@pytest.mark.parametrize(
    ("block_keyword", "edge"),
    [
        ("always", "posedge"),
        ("always", "negedge"),
        ("always_ff", "posedge"),
        ("always_ff", "negedge"),
    ],
    ids=["always_posedge", "always_negedge", "always_ff_posedge", "always_ff_negedge"],
)
def test_one_edge_states_clock_across_block_types(block_keyword: str, edge: str) -> None:
    result = _classify(f"{block_keyword} @({edge} clk) q <= d;")

    assert result.status is Statedness.STATED
    assert result.value == "clk"
    assert result.evidence == {"clk"}


@pytest.mark.parametrize(
    "block",
    [
        "always @(posedge clks[0]) q <= d;",
        "always_ff @(negedge clks[2]) q <= d;",
    ],
    ids=["always_select_index_0", "always_ff_select_index_2"],
)
def test_selected_edge_signal_names_root_signal(block: str) -> None:
    result = _classify(block)

    assert result.status is Statedness.STATED
    assert result.value == "clks"
    assert result.evidence == {"clks"}


@pytest.mark.parametrize(
    "event_expr",
    [
        "posedge clk iff en",
        "negedge clk iff (en && ready)",
    ],
    ids=["posedge_iff_simple", "negedge_iff_compound"],
)
def test_clock_event_with_iff_preserves_clock_name(event_expr: str) -> None:
    result = _classify(f"always_ff @({event_expr}) q <= d;")

    assert result.status is Statedness.STATED
    assert result.value == "clk"
    assert result.evidence == {"clk"}


@pytest.mark.parametrize(
    "block",
    [
        "always @(a or b) q = a & b;",
        "always_ff @(posedge clk, negedge rst_n) q <= d;",
        "always @(posedge clk or negedge clk) q <= d;",
        "always_latch if (en) q <= d;",
    ],
    ids=["level_sensitive_list", "two_edges_comma_form", "opposite_edges_same_signal", "always_latch"],
)
def test_blocks_without_unique_edge_state_no_clock(block: str) -> None:
    result = _classify(block)

    assert result.status is Statedness.SILENT
    assert result.value is None
    assert not result.is_stated


def test_macro_written_edge_states_clock() -> None:
    """A macro-written edge still states the block's clock."""
    code = """
    `define CLK_EDGE posedge clk
    module m(input logic clk, d, output logic q);
      always_ff @(`CLK_EDGE)
        q <= d;
    endmodule
    """
    result = _classify(code)

    assert result.is_stated
    assert result.value == "clk"
    assert result.evidence == {"clk"}


@pytest.mark.parametrize(
    ("edge", "signal_name"),
    [
        ("negedge", "rst_n"),
        ("posedge", "rst"),
    ],
    ids=["negedge_rst_n", "posedge_rst"],
)
def test_single_edge_on_reset_named_signal_states_it_as_clock(edge: str, signal_name: str) -> None:
    """The clock classifier states what the syntax says: a single edge-qualified
    signal in the sensitivity list is stated as the block's clock, regardless
    of whether its identifier resembles a reset signal.
    """
    result = _classify(f"always_ff @({edge} {signal_name}) q <= 0;")

    assert result.status is Statedness.STATED
    assert result.value == signal_name
    assert result.evidence == {signal_name}


@pytest.mark.parametrize(
    ("code", "expected_leaf", "expected_path"),
    [
        (
            "interface ifc; logic clk; endinterface "
            "module m(ifc buses[2], input logic d, output logic q); "
            "always_ff @(posedge buses[0].clk) q <= d; endmodule",
            "clk",
            "buses.clk",
        ),
        (
            "module top_scope; interface ifc; logic clk; endinterface; ifc bus(); endmodule "
            "module m(input logic d, output logic q); "
            "always_ff @(posedge top_scope.bus.clk) q <= d; endmodule",
            "clk",
            "top_scope.bus.clk",
        ),
        (
            "package pkg; logic clk; endpackage "
            "module m(input logic d, output logic q); "
            "always @(edge pkg::clk) q <= d; endmodule",
            "clk",
            "pkg::clk",
        ),
        (
            "interface ifc; logic clk; endinterface "
            "module m(ifc bus, input logic d, output logic q); "
            "always @(edge bus.clk) q <= d; endmodule",
            "clk",
            "bus.clk",
        ),
    ],
    ids=["select_on_interface_array", "three_level_hierarchical_path", "edge_keyword_on_package_signal", "edge_keyword_on_interface_member"],
)
def test_qualified_edge_signal_names_leaf_and_preserves_path(
    code: str, expected_leaf: str, expected_path: str
) -> None:
    """A qualified clock states the leaf name as its value and the reference path without selects as evidence."""
    result = _classify(code)

    assert result.status is Statedness.STATED
    assert result.value == expected_leaf
    assert result.evidence == {expected_path}


@pytest.mark.parametrize(
    "event_list",
    [
        "edge clk or negedge rst_n",
        "edge clk, posedge clk2",
    ],
    ids=["edge_with_negedge_rst", "edge_with_posedge_clk2"],
)
def test_edge_keyword_with_second_edge_is_silent(event_list: str) -> None:
    """An edge keyword along with a second edge does not say which is the clock and is silent."""
    code = (
        f"module m(input logic clk, clk2, rst_n, d, output logic q); "
        f"always_ff @({event_list}) q <= d; "
        f"endmodule"
    )
    result = _classify(code)

    assert result.status is Statedness.SILENT
    assert result.value is None
    assert not result.is_stated

