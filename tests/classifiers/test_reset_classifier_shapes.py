"""Unit tests for `classify_reset` boundary shapes and agreed SystemVerilog patterns."""
from __future__ import annotations

import pyslang as sl
import pytest

from src.pkg.classifiers.reset_polarity import ResetBranch
from src.pkg.parser.syntax import EdgeKind
from src.pkg.semantic.models.reset_style import ResetStyle
from src.pkg.classifiers.reset import classify_reset
from src.pkg.classifiers.classification import Classification, Statedness


def _classify(code_or_block: str) -> Classification[str]:
    if "module " in code_or_block:
        src = code_or_block
    else:
        src = (
            f"module m(input logic [3:0] clks, input logic clk, rst, rst_n, en, a, b, d, output logic q); "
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
    return classify_reset(found[0])


@pytest.mark.parametrize(
    ("pred", "expected_signal"),
    [
        ("rst_n == 1'b0", "rst_n"),
        ("~rst_n", "rst_n"),
        ("rst_n === 0", "rst_n"),
        ("rst", "rst"),
        ("en && !rst_n", "rst_n"),
    ],
    ids=["equality_to_zero", "bitwise_not", "case_equality_to_zero", "active_high", "compound_with_enable"],
)
def test_asynchronous_reset_condition_predicate_forms(pred: str, expected_signal: str) -> None:
    edge = "posedge" if expected_signal == "rst" else "negedge"
    code = f"always_ff @(posedge clk or {edge} {expected_signal}) if ({pred}) q <= 0; else q <= d;"
    result = _classify(code)

    assert result.status is Statedness.STATED
    assert result.value is ResetStyle.ASYNC
    assert result.evidence == {expected_signal}


def test_unique_if_statement_states_asynchronous_reset() -> None:
    result = _classify("always_ff @(posedge clk or negedge rst_n) unique if (!rst_n) q <= 0; else q <= d;")

    assert result.status is Statedness.STATED
    assert result.value is ResetStyle.ASYNC
    assert result.evidence == {"rst_n"}


@pytest.mark.parametrize(
    "prefix",
    [
        "logic tmp;\n",
        "// leading comment line\n",
        "`define NOP ;\n `NOP\n",
    ],
    ids=["declaration", "comment", "empty_statement_macro"],
)
def test_items_preceding_top_level_reset_test_do_not_hide_reset(prefix: str) -> None:
    code = f"""
    always_ff @(posedge clk or negedge rst_n) begin
      {prefix}
      if (!rst_n) q <= 0;
      else        q <= d;
    end
    """
    result = _classify(code)

    assert result.status is Statedness.STATED
    assert result.value is ResetStyle.ASYNC
    assert result.evidence == {"rst_n"}


def test_else_if_chain_identifies_tested_edge_signal() -> None:
    code = """
    always_ff @(posedge clk or negedge rst_n) begin
      if (a)           q <= 1;
      else if (!rst_n) q <= 0;
      else             q <= d;
    end
    """
    result = _classify(code)

    assert result.status is Statedness.STATED
    assert result.value is ResetStyle.ASYNC
    assert result.evidence == {"rst_n"}


@pytest.mark.parametrize(
    "event_list",
    [
        "posedge clk, negedge rst_n",
        "(posedge clk) or (negedge rst_n)",
        "posedge clk iff en or negedge rst_n",
        "posedge clks[0] or negedge rst_n",
    ],
    ids=["comma_form", "parenthesized", "clock_with_iff", "selected_clock_edge"],
)
def test_edge_list_syntax_variations_state_async_reset(event_list: str) -> None:
    code = f"always_ff @({event_list}) if (!rst_n) q <= 0; else q <= d;"
    result = _classify(code)

    assert result.status is Statedness.STATED
    assert result.value is ResetStyle.ASYNC
    assert result.evidence == {"rst_n"}


def test_plain_always_block_with_edges_states_async_reset() -> None:
    result = _classify("always @(posedge clk or negedge rst_n) if (!rst_n) q <= 0; else q <= d;")

    assert result.status is Statedness.STATED
    assert result.value is ResetStyle.ASYNC
    assert result.evidence == {"rst_n"}


@pytest.mark.parametrize(
    "block",
    [
        "always @(posedge clk) q <= d;",
        "always_ff @(posedge clk or posedge a or negedge rst_n) q <= d;",
        "always_latch if (!rst_n) q <= 0; else if (en) q <= d;",
        "initial if (!rst_n) q = 0;",
    ],
    ids=["single_edge_no_test", "multiple_edges_none_tested", "always_latch_with_if", "initial_with_if"],
)
def test_blocks_stating_no_reset_are_silent(block: str) -> None:
    result = _classify(block)

    assert result.status is Statedness.SILENT
    assert result.value is None
    assert not result.is_stated


def test_reset_condition_inside_macro_body_is_stated() -> None:
    """A reset condition written in a macro body is still a stated reset."""
    code = """
    `define RESET_IF(rst, val) if (!rst) val <= 0; else
    module m(input logic clk, rst_n, d, output logic q);
      always_ff @(posedge clk or negedge rst_n) begin
        `RESET_IF(rst_n, q)
        q <= d;
      end
    endmodule
    """
    result = _classify(code)

    assert result.is_stated
    assert result.value is ResetStyle.ASYNC
    assert result.evidence == {"rst_n"}


def test_edge_list_inside_macro_body_is_stated() -> None:
    """An edge list written in a macro body still states the block's reset candidates."""
    code = """
    `define CLK_EDGE posedge clk
    module m(input logic clk, rst_n, d, output logic q);
      always_ff @(`CLK_EDGE)
        if (!rst_n) q <= 0; else q <= d;
    endmodule
    """
    result = _classify(code)

    assert result.is_stated
    assert result.value is ResetStyle.SYNC
    assert result.evidence == {"rst_n"}


@pytest.mark.parametrize(
    ("pred", "expected_evidence"),
    [
        ("en", {"en"}),
        ("en && !rst_n", {"en", "rst_n"}),
        ("rst", {"rst"}),
    ],
    ids=["enable_signal", "compound_enable_and_reset", "active_high_reset"],
)
def test_single_edge_block_states_sync_candidate_with_tested_signals(
    pred: str, expected_evidence: set[str]
) -> None:
    code = f"always_ff @(posedge clk) if ({pred}) q <= 0; else q <= d;"
    result = _classify(code)

    assert result.status is Statedness.STATED
    assert result.value is ResetStyle.SYNC
    assert result.evidence == expected_evidence


@pytest.mark.parametrize(
    ("code", "expected_evidence"),
    [
        (
            "interface ifc; logic clk, rst_n; endinterface "
            "module m(ifc buses[2], input logic clk, input logic d, output logic q); "
            "always_ff @(posedge clk or negedge buses[0].rst_n) if (!buses[0].rst_n) q <= 0; else q <= d; "
            "endmodule",
            {"buses.rst_n"},
        ),
        (
            "module top_scope; interface ifc; logic rst_n; endinterface; ifc bus(); endmodule "
            "module m(input logic clk, d, output logic q); "
            "always_ff @(posedge clk or negedge top_scope.bus.rst_n) if (!top_scope.bus.rst_n) q <= 0; else q <= d; "
            "endmodule",
            {"top_scope.bus.rst_n"},
        ),
        (
            "package pkg; logic rst_n; endpackage "
            "module m(input logic clk, d, output logic q); "
            "always_ff @(posedge clk or negedge pkg::rst_n) if (!pkg::rst_n) q <= 0; else q <= d; "
            "endmodule",
            {"pkg::rst_n"},
        ),
    ],
    ids=["select_on_interface_array", "three_level_hierarchical_path", "package_scoped_reset"],
)
def test_qualified_reset_signals_state_async_reset(code: str, expected_evidence: set[str]) -> None:
    """A qualified asynchronous reset signal keeps its reference path without selects as evidence."""
    result = _classify(code)

    assert result.status is Statedness.STATED
    assert result.value is ResetStyle.ASYNC
    assert result.evidence == expected_evidence


@pytest.mark.parametrize(
    "body",
    [
        "case (rst_n) 1'b0: q <= 0; default: q <= d; endcase",
        "q <= d + (!rst_n ? 0 : 1);",
        "begin q = 0; q <= d; end",
    ],
    ids=["case_statement_reset", "conditional_expression_nested_in_larger_expression", "edge_signal_never_tested"],
)
def test_reset_shapes_silent_by_decision(body: str) -> None:
    """Reset shapes that stay silent by decision (strict top-level `if` or `else if` chain).
    These are documented boundaries, not claims about hardware behavior.
    """
    code = f"always_ff @(posedge clk or negedge rst_n) {body}"
    result = _classify(code)

    assert result.status is Statedness.SILENT
    assert result.value is None
    assert not result.is_stated


@pytest.mark.parametrize(
    ("body", "asserted"),
    [
        ("begin q = 0; if (!rst_n) q <= 0; else q <= d; end", ResetBranch.THEN),
        ("begin q = 0; if (rst_n) q <= d; else q <= 0; end", ResetBranch.ELSE),
        ("case (a) 1'b0: if (!rst_n) q <= 0; default: q <= d; endcase", ResetBranch.THEN),
    ],
    ids=["reset_test_after_assignment", "inverted_reset_test_after_assignment", "reset_test_inside_case"],
)
def test_reset_tested_after_the_first_statement_is_implied(body: str, asserted: str) -> None:
    """An edge signal that an `if` tests somewhere other than the first statement is a reset the list and the test
    imply: `IMPLIED`, not stated. The asserted branch still comes from the edge."""
    result = _classify(f"always_ff @(posedge clk or negedge rst_n) {body}")

    assert result.status is Statedness.IMPLIED
    assert result.value is ResetStyle.ASYNC
    assert result.evidence == {"rst_n"}
    assert not result.is_stated
    assert result.has_value
    assert [(test.signal, test.asserted, test.stated) for test in result.tests] == [("rst_n", asserted, False)]


@pytest.mark.parametrize(
    ("condition", "asserted"),
    [
        ("!rst_n", ResetBranch.THEN),
        ("~rst_n", ResetBranch.THEN),
        ("rst_n == 1'b0", ResetBranch.THEN),
        ("rst_n === 0", ResetBranch.THEN),
        ("rst_n != 1", ResetBranch.THEN),
        ("rst_n", ResetBranch.ELSE),
        ("!(!rst_n)", ResetBranch.ELSE),
        ("rst_n == 1'b1", ResetBranch.ELSE),
        ("en && !rst_n", ResetBranch.THEN),
        ("!rst_n && en", ResetBranch.THEN),
        ("rst_n && en", None),
        ("!rst_n || en", None),
        ("rst_n < 1", None),
    ],
)
def test_asserted_branch_is_read_from_the_edge(condition: str, asserted: str | None) -> None:
    """`negedge rst_n` is asserted when `rst_n` is 0: a condition true at 0 makes the `if` branch the reset branch,
    a condition true at 1 makes the `else` branch. A condition that does not say is `None`, never a guess."""
    result = _classify(f"always_ff @(posedge clk or negedge rst_n) if ({condition}) q <= 0; else q <= d;")

    assert [test.asserted for test in result.tests if test.signal == "rst_n"] == [asserted]


def test_active_high_reset_edge_reads_the_other_level() -> None:
    result = _classify("always_ff @(posedge clk or posedge rst) if (rst) q <= 0; else q <= d;")

    assert [test.asserted for test in result.tests] == [ResetBranch.THEN]


def test_a_synchronous_reset_has_no_edge_to_read_its_branch_from() -> None:
    result = _classify("always_ff @(posedge clk) if (rst) q <= 0; else q <= d;")

    assert result.status is Statedness.STATED
    assert [(test.signal, test.asserted) for test in result.tests] == [("rst", None)]


def test_classification_carries_every_edge_and_each_reset_signal_with_its_edge() -> None:
    result = _classify("always_ff @(posedge clk or negedge rst_n) if (!rst_n) q <= 0; else q <= d;")

    assert result.edges == ((EdgeKind.POSEDGE, "clk"), (EdgeKind.NEGEDGE, "rst_n"))
    assert [(signal.path, signal.edge) for signal in result.signals] == [("rst_n", EdgeKind.NEGEDGE)]


def test_silent_block_still_carries_its_edges() -> None:
    result = _classify("always_ff @(posedge clk or negedge rst_n) q <= d;")

    assert result.status is Statedness.SILENT
    assert result.edges == ((EdgeKind.POSEDGE, "clk"), (EdgeKind.NEGEDGE, "rst_n"))


def _classify_with_tree(src: str) -> Classification[str]:
    tree = sl.SyntaxTree.fromText(src)
    found = []

    def walk(node: sl.SyntaxNode) -> None:
        if node.kind.name in ("AlwaysBlock", "AlwaysFFBlock"):
            found.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    assert found, f"No procedural block found in: {src}"
    return classify_reset(found[0], tree)


def test_reset_stated_in_a_macro_body_is_expanded_with_the_macro() -> None:
    result = _classify_with_tree(
        """
        `define RESET_IF(rst, val) if (!rst) val <= 0; else
        module m(input logic clk, rst_n, d, output logic q);
          always_ff @(posedge clk or negedge rst_n) begin
            `RESET_IF(rst_n, q)
            q <= d;
          end
        endmodule
        """
    )

    assert result.status is Statedness.EXPANDED
    assert result.is_stated
    assert result.value is ResetStyle.ASYNC
    assert result.evidence == {"rst_n"}
    assert result.expansion is not None
    assert result.expansion["macro"] == "RESET_IF"


def test_reset_written_at_the_block_is_stated_even_when_the_clock_comes_from_a_macro() -> None:
    result = _classify_with_tree(
        """
        `define CLK_EDGE posedge clk
        module m(input logic clk, rst_n, d, output logic q);
          always_ff @(`CLK_EDGE) if (!rst_n) q <= 0; else q <= d;
        endmodule
        """
    )

    assert result.status is Statedness.STATED
    assert result.expansion is None
