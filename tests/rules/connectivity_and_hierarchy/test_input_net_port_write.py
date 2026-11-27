"""INPUT_NET_PORT_WRITE and NO_INPUT_PORT_WRITE split the writes to an input port by what the port is: a variable
rejects every write, a net accepts a continuous write and turns into an inout port."""
from __future__ import annotations

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.rules.connectivity_and_hierarchy.drivers.input_net_port_write import InputNetPortWriteRule
from src.pkg.rules.connectivity_and_hierarchy.drivers.no_input_port_write import NoInputPortWriteRule
from src.pkg.semantic.symbol import Symbol
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker


def _reports(code: str) -> tuple[int, int]:
    """`(NO_INPUT_PORT_WRITE findings, INPUT_NET_PORT_WRITE findings)` for the code."""
    symbol_table = SymbolTable()
    tree = parse_text(code)
    Walker(dispatch).walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    return len(NoInputPortWriteRule().run(symbol_table)), len(InputNetPortWriteRule().run(symbol_table))


def test_a_continuous_write_to_an_input_wire_is_the_net_rule() -> None:
    assert _reports("module top(input wire a, output wire y); assign a = 1'b0; assign y = a; endmodule") == (0, 1)


def test_an_input_that_states_no_kind_is_a_net() -> None:
    assert _reports("module top(input a, output wire y); assign a = 1'b0; assign y = a; endmodule") == (0, 1)


def test_a_continuous_write_to_an_input_variable_is_the_defect_rule() -> None:
    assert _reports("module top(input logic a, output wire y); assign a = 1'b0; assign y = a; endmodule") == (1, 0)


def test_a_procedural_write_to_an_input_variable_is_the_defect_rule() -> None:
    code = "module top(input reg a, output reg y); always @* begin a = 1'b0; y = a; end endmodule"
    assert _reports(code) == (1, 0)


def test_an_input_declared_in_the_port_list_and_as_a_variable_below_is_a_variable() -> None:
    code = "module top(a, y); input a; reg a; output wire y; always @* a = 1'b0; assign y = a; endmodule"
    assert _reports(code) == (1, 0)


def test_a_port_whose_declaration_does_not_say_is_judged_as_the_risk() -> None:
    symbol_table = SymbolTable()
    symbol = Symbol(name="a", kind="variable")
    symbol.is_port = True
    symbol.port_direction = "input"
    symbol.add_declaration({"line": 1, "col": 1})
    symbol.add_use({"line": 2, "col": 1}, write=True)
    symbol_table.global_scope.define(symbol)
    assert (len(NoInputPortWriteRule().run(symbol_table)), len(InputNetPortWriteRule().run(symbol_table))) == (0, 1)


def test_a_read_only_input_wire_is_not_reported() -> None:
    assert _reports("module top(input wire a, output wire y); assign y = a; endmodule") == (0, 0)
