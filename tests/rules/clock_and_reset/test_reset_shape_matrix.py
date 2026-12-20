"""One FSM state register, its reset written in different shapes, read by every rule that depends on a reset.

A reset is a convention the tool defines once (`classify_reset`), so every reset rule must agree on the same block.
Each row is one spelling and the reset rules that report it; the clean rows pin that no rule reports a reset the
code shows. A row that names a rule is a `reports`; a row with none is `clean`, or a documented `gap` where the
comment says so."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze

RESET_RULES = {
    "ASYNC_RESET_AS_DATA",
    "ASYNC_RESET_XZ_VALUE",
    "MISSING_STATE_REGISTER_RESET",
    "MULTI_CLOCK_PROCEDURAL_BLOCK",
    "NO_MIXED_RESET_STYLE",
    "RESET_SIGNAL_NAMING",
}

HEADER = (
    "package pk; logic rst_n; endpackage\n"
    "interface bus_if; logic rst_n; endinterface\n"
    "`define RSTIF(r) if (!r)\n"
    "module m (\n"
    "  input logic clk, input logic clk_b, input logic rst_n, input logic rst, input logic en,\n"
    "  input logic d, bus_if bus, output logic [1:0] state, output logic z, output logic q\n"
    ");\n"
)
CASE = "    case (state)\n      2'd0: state <= 2'd1;\n      default: state <= 2'd0;\n    endcase\n"


def _always(sensitivity: str, body: str) -> str:
    return f"  always @({sensitivity}) begin\n{body}  end\nendmodule\n"


ASYNC = "posedge clk or negedge rst_n"
SHAPES = {
    "plain_async": (_always(ASYNC, f"    if (!rst_n) state <= 2'd0; else begin\n{CASE}    end\n"), set()),
    # A second edge signal no condition tests may be a reset or a second clock, so the block is not taken for an
    # asynchronous reset: the state-register rule has no reset branch to report on, the clock rule reports.
    "second_edge_signal_never_tested": (_always(ASYNC, CASE), {"MULTI_CLOCK_PROCEDURAL_BLOCK"}),
    "reset_tested_after_another_statement": (
        _always(ASYNC, f"    q <= d;\n    if (!rst_n) state <= 2'd0; else begin\n{CASE}    end\n"),
        set(),
    ),
    "reset_tested_after_another_statement_state_missing": (
        _always(ASYNC, f"    q <= d;\n    if (!rst_n) z <= 1'b0; else begin\n{CASE}    end\n"),
        {"MISSING_STATE_REGISTER_RESET"},
    ),
    "qualified_reset": (
        _always("posedge clk or negedge bus.rst_n", f"    if (!bus.rst_n) state <= 2'd0; else begin\n{CASE}    end\n"),
        set(),
    ),
    "reset_test_written_in_a_macro": (
        _always(ASYNC, f"    `RSTIF(rst_n) state <= 2'd0; else begin\n{CASE}    end\n"),
        set(),
    ),
    "inverted_polarity_state_reset_in_else": (
        _always(ASYNC, f"    if (rst_n) begin\n{CASE}    end else state <= 2'd0;\n"),
        set(),
    ),
    "inverted_polarity_state_missing_from_else": (
        _always(ASYNC, f"    if (rst_n) begin\n{CASE}    end else z <= 1'b0;\n"),
        {"MISSING_STATE_REGISTER_RESET"},
    ),
    # Gap: `rst_n || en` is true in both reset and normal operation, so the code does not say which branch is the
    # reset branch. The rule stays silent rather than guess.
    "condition_does_not_say_which_branch_resets": (
        _always(ASYNC, f"    if (rst_n || en) begin\n{CASE}    end else z <= 1'b0;\n"),
        set(),
    ),
    "reset_tested_inside_a_case": (
        _always(ASYNC, "    case (state)\n      2'd0: if (!rst_n) state <= 2'd1;\n      default: state <= 2'd0;\n    endcase\n"),
        set(),
    ),
    "sync_reset_top_level": (_always("posedge clk", f"    if (rst) state <= 2'd0; else begin\n{CASE}    end\n"), set()),
    "sync_no_reset": (_always("posedge clk", CASE), set()),
    "two_clocks_no_reset": (_always("posedge clk or posedge clk_b", CASE), {"MULTI_CLOCK_PROCEDURAL_BLOCK"}),
    # The clock's own edge is not a reset, so its (missing) suffix is not a polarity mismatch.
    "falling_edge_clock_with_stated_reset": (
        _always("negedge clk or negedge rst_n", f"    if (!rst_n) state <= 2'd0; else begin\n{CASE}    end\n"),
        set(),
    ),
    "stated_reset_edge_and_suffix_disagree": (
        _always("posedge clk or negedge rst", f"    if (!rst) state <= 2'd0; else begin\n{CASE}    end\n"),
        {"RESET_SIGNAL_NAMING"},
    ),
}


@pytest.mark.parametrize(("source", "expected"), SHAPES.values(), ids=SHAPES.keys())
def test_every_reset_rule_agrees_on_the_same_reset(tmp_path: Path, source: str, expected: set[str]) -> None:
    path = tmp_path / "m.sv"
    path.write_text(HEADER + source, encoding="utf-8")

    result = analyze([path])

    assert {d["code"] for d in result.diagnostics} & RESET_RULES == expected
