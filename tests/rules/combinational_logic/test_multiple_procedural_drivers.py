"""MULTIPLE_PROCEDURAL_DRIVERS and NO_MULTIPLE_DRIVERS split the pairs of drivers of one variable by what the
language says about the pair: plain procedural blocks are allowed and unordered, the rest are ruled out."""
from __future__ import annotations

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.rules.combinational_logic.multiple_procedural_drivers import MultipleProceduralDriversRule
from src.pkg.rules.combinational_logic.no_multiple_drivers import NoMultipleDriversRule
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker
from tests.support.parse_diagnostics import assert_no_parse_errors


def _reports(code: str) -> tuple[int, int]:
    """`(NO_MULTIPLE_DRIVERS findings, MULTIPLE_PROCEDURAL_DRIVERS findings)` for the code."""
    symbol_table = SymbolTable()
    tree = parse_text(code)
    assert_no_parse_errors("tests/rules/combinational_logic/test_multiple_procedural_drivers.py", tree)
    Walker(dispatch).walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    return len(NoMultipleDriversRule().run(symbol_table)), len(MultipleProceduralDriversRule().run(symbol_table))


def test_two_plain_always_blocks_are_unordered_not_illegal() -> None:
    code = "module top(input clk, input d, output logic y); always @(posedge clk) y <= d; always @(negedge clk) y <= ~d; endmodule"
    assert _reports(code) == (0, 1)


def test_an_initial_block_beside_a_plain_always_block_is_unordered() -> None:
    code = "module top(input clk, input d, output logic y); initial y = 1'b0; always @(posedge clk) y <= d; endmodule"
    assert _reports(code) == (0, 1)


def test_two_initial_blocks_are_unordered() -> None:
    assert _reports("module top(output logic y); initial y = 1'b0; initial y = 1'b1; endmodule") == (0, 1)


def test_an_initial_block_beside_an_always_ff_block_is_illegal() -> None:
    code = "module top(input clk, input d, output logic y); initial y = 1'b0; always_ff @(posedge clk) y <= d; endmodule"
    assert _reports(code) == (1, 0)


def test_an_always_comb_block_beside_a_plain_always_block_is_illegal() -> None:
    code = "module top(input a, input b, output logic y); always_comb y = a; always @(b) y = b; endmodule"
    assert _reports(code) == (1, 0)


def test_an_always_latch_block_beside_a_plain_always_block_is_illegal() -> None:
    code = "module top(input a, input en, output logic y); always_latch if (en) y = a; always @(a) y = 1'b0; endmodule"
    assert _reports(code) == (1, 0)


def test_a_plain_always_block_without_a_sensitivity_list_is_not_checked() -> None:
    code = "module top(output logic y); always #5 y = 1'b0; always #7 y = 1'b1; endmodule"
    assert _reports(code) == (0, 1)


def test_a_continuous_assign_beside_a_plain_always_block_is_illegal() -> None:
    code = "module top(input clk, input d, output logic y); assign y = d; always @(posedge clk) y <= d; endmodule"
    assert _reports(code) == (1, 0)


def test_a_continuous_assign_beside_an_initial_block_is_illegal() -> None:
    assert _reports("module top(input d, output logic y); initial y = 1'b0; assign y = d; endmodule") == (1, 0)


def test_a_variable_with_an_illegal_pair_and_an_unordered_pair_gets_one_finding_of_each() -> None:
    code = """
module top(input clk, input d, output logic y);
  always_ff @(posedge clk) y <= d;
  always @(negedge clk) y <= ~d;
  initial y = 1'b0;
endmodule"""
    no_multiple, procedural = _reports(code)
    assert no_multiple == 1
    assert procedural == 1


def test_a_final_block_beside_a_plain_always_block_stays_with_the_rule_for_illegal_pairs() -> None:
    code = "module top(input clk, input d, output logic y); always @(posedge clk) y <= d; final y = 1'b0; endmodule"
    assert _reports(code) == (1, 0)


def test_plain_procedural_blocks_writing_disjoint_bits_are_not_reported() -> None:
    code = "module top(input a, input b, output logic [1:0] y); always @(a) y[0] = 1'b1; always @(b) y[1] = 1'b0; endmodule"
    assert _reports(code) == (0, 0)
