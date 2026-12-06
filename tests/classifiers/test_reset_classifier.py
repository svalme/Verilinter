"""`classify_reset` states a reset only when the block's own code states it; a block with no reset is silent."""
from __future__ import annotations

import pyslang as sl
import pytest

from src.pkg.semantic.models.reset_style import ResetStyle
from src.pkg.classifiers.reset import classify_reset
from src.pkg.classifiers.classification import Classification, Statedness


def _classify(block: str) -> Classification[str]:
    tree = sl.SyntaxTree.fromText(
        f"module m(input logic clk, rst_n, en, a, b, d, output logic q); {block} endmodule"
    )
    found = []

    def walk(node) -> None:
        if node.kind.name in ("AlwaysBlock", "AlwaysFFBlock", "AlwaysCombBlock"):
            found.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return classify_reset(found[0])


def test_edge_signal_tested_in_the_top_level_condition_states_an_async_reset() -> None:
    result = _classify("always_ff @(posedge clk or negedge rst_n) if (!rst_n) q <= 0; else q <= d;")

    assert result.status is Statedness.STATED
    assert result.value is ResetStyle.ASYNC
    assert result.evidence == {"rst_n"}


def test_second_edge_never_tested_states_no_reset() -> None:
    result = _classify("always_ff @(posedge clk or posedge a) q <= d;")

    assert result.status is Statedness.SILENT
    assert result.value is None
    assert not result.is_stated


def test_single_edge_block_with_no_reset_is_silent() -> None:
    assert _classify("always_ff @(posedge clk) q <= d;").status is Statedness.SILENT


def test_single_edge_block_testing_a_signal_states_a_sync_candidate_with_its_signals() -> None:
    result = _classify("always_ff @(posedge clk) if (!rst_n) q <= 0; else q <= d;")

    assert result.status is Statedness.STATED
    assert result.value is ResetStyle.SYNC
    assert result.evidence == {"rst_n"}


def test_block_without_edges_is_silent() -> None:
    assert _classify("always_comb q = d;").status is Statedness.SILENT


def test_only_stated_and_expanded_classifications_carry_a_value() -> None:
    assert Classification.stated("sync").is_stated
    assert Classification(Statedness.EXPANDED, "sync").is_stated
    assert not Classification.silent().is_stated
    assert not Classification(Statedness.UNSEEN).is_stated


def test_a_reset_that_is_an_interface_member_is_stated_with_its_whole_path() -> None:
    tree = sl.SyntaxTree.fromText(
        "interface ifc; logic clk, rst_n; endinterface "
        "module m(ifc bus, input logic d, output logic q); "
        "always_ff @(posedge bus.clk or negedge bus.rst_n) if (!bus.rst_n) q <= 0; else q <= d; endmodule"
    )
    found = []

    def walk(node) -> None:
        if node.kind.name == "AlwaysFFBlock":
            found.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    result = classify_reset(found[0])

    assert result.status is Statedness.STATED
    assert result.value is ResetStyle.ASYNC
    assert result.evidence == {"bus.rst_n"}


def test_conditional_expression_that_is_the_whole_first_assignment_states_the_reset() -> None:
    sync = _classify("always @(posedge clk) q <= (rst_n) ? d : 1'b0;")
    async_ = _classify("always @(posedge clk or negedge rst_n) q <= ~rst_n ? 1'b0 : d;")

    assert (sync.value, sync.evidence) == (ResetStyle.SYNC, {"rst_n"})
    assert (async_.value, async_.evidence) == (ResetStyle.ASYNC, {"rst_n"})


def test_conditional_expression_that_is_not_the_whole_first_assignment_states_no_reset() -> None:
    inside_larger = _classify("always @(posedge clk) q <= d + (rst_n ? 1 : 0);")
    after_another_statement = _classify("always @(posedge clk) begin q <= d; q <= rst_n ? 1'b0 : d; end")

    assert inside_larger.status is Statedness.SILENT
    assert after_another_statement.status is Statedness.SILENT
