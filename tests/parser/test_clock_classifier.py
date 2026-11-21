"""`classify_clock` states a clock only when the block's sensitivity list names exactly one edge signal."""
from __future__ import annotations

import pyslang as sl
import pytest

from src.pkg.parser._syntax_queries.classifiers.clock import classify_clock
from src.pkg.semantic.classification import Classification, Statedness


def _classify(block: str) -> Classification[str]:
    tree = sl.SyntaxTree.fromText(f"module m(input logic [3:0] clks, input logic clk, rst_n, a, d, output logic q); {block} endmodule")
    found = []

    def walk(node) -> None:
        if node.kind.name in ("AlwaysBlock", "AlwaysFFBlock", "AlwaysCombBlock", "InitialBlock"):
            found.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return classify_clock(found[0])


@pytest.mark.parametrize("edge", ["posedge", "negedge"])
def test_one_edge_signal_is_the_stated_clock(edge: str) -> None:
    result = _classify(f"always_ff @({edge} clk) q <= d;")

    assert result.status is Statedness.STATED
    assert result.value == "clk"
    assert result.evidence == {"clk"}


def test_edge_on_a_select_is_an_edge_of_the_selected_signal() -> None:
    assert _classify("always_ff @(posedge clks[1]) q <= d;").value == "clks"


def test_several_edges_do_not_say_which_is_the_clock() -> None:
    result = _classify("always_ff @(posedge clk or negedge rst_n) if (!rst_n) q <= 0; else q <= d;")

    assert result.status is Statedness.SILENT
    assert result.value is None


def test_two_edges_of_one_signal_are_silent() -> None:
    assert _classify("always_ff @(posedge clk or negedge clk) q <= d;").status is Statedness.SILENT


@pytest.mark.parametrize("block", ["always_comb q = d;", "always @(a) q = d;", "always @* q = d;", "initial q = 0;"])
def test_block_without_an_edge_states_no_clock(block: str) -> None:
    assert _classify(block).status is Statedness.SILENT


def _classify_with(prelude: str, body: str) -> Classification[str]:
    tree = sl.SyntaxTree.fromText(f"{prelude} module m(ifc bus, input logic d, output logic q); {body} endmodule")
    found = []

    def walk(node) -> None:
        if node.kind.name in ("AlwaysBlock", "AlwaysFFBlock"):
            found.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return classify_clock(found[0])


@pytest.mark.parametrize(
    ("body", "leaf", "path"),
    [
        ("always_ff @(posedge bus.clk) q <= d;", "clk", "bus.clk"),
        ("always_ff @(posedge pkg::clk) q <= d;", "clk", "pkg::clk"),
    ],
)
def test_a_qualified_clock_is_named_by_its_own_name_and_keeps_its_path(body: str, leaf: str, path: str) -> None:
    result = _classify_with("package pkg; logic clk; endpackage interface ifc; logic clk, rst_n; endinterface", body)

    assert result.status is Statedness.STATED
    assert result.value == leaf
    assert result.evidence == {path}


def test_an_edge_event_states_its_signal_as_the_clock() -> None:
    result = _classify("always @(edge clk) q <= d;")

    assert result.status is Statedness.STATED
    assert result.value == "clk"


def test_two_qualified_edges_of_different_members_are_two_signals() -> None:
    result = _classify_with(
        "interface ifc; logic clk, rst_n; endinterface",
        "always_ff @(posedge bus.clk or negedge bus.rst_n) if (!bus.rst_n) q <= 0; else q <= d;",
    )

    assert result.status is Statedness.SILENT
