"""MULTIPLE_NET_DRIVERS and NO_MULTIPLE_DRIVERS split the continuous drivers of one signal by what the signal is: a
net resolves them, a variable accepts one."""
from __future__ import annotations

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.rules.combinational_logic.multiple_net_drivers import MultipleNetDriversRule
from src.pkg.rules.combinational_logic.no_multiple_drivers import NoMultipleDriversRule
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker


def _reports(code: str) -> tuple[int, int]:
    """`(NO_MULTIPLE_DRIVERS findings, MULTIPLE_NET_DRIVERS findings)` for the code."""
    symbol_table = SymbolTable()
    tree = parse_text(code)
    Walker(dispatch).walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    return len(NoMultipleDriversRule().run(symbol_table)), len(MultipleNetDriversRule().run(symbol_table))


def test_two_continuous_assigns_to_a_wire_are_resolved_not_illegal() -> None:
    assert _reports("module top(input a, input b, output wire y); assign y = a; assign y = b; endmodule") == (0, 1)


def test_two_continuous_assigns_to_a_variable_are_illegal() -> None:
    assert _reports("module top(input a, input b, output logic y); assign y = a; assign y = b; endmodule") == (1, 0)


def test_a_net_declared_in_the_body_is_a_net() -> None:
    code = "module top(input a, input b, output y); wire w; assign w = a; assign w = b; assign y = w; endmodule"
    assert _reports(code) == (0, 1)


def test_a_continuous_assign_beside_a_procedural_write_is_illegal_for_a_net_too() -> None:
    code = "module top(input a, input b, output wire y); assign y = a; always @(b) y = b; endmodule"
    assert _reports(code) == (1, 0)


def test_two_tristate_assigns_to_a_bus_are_reported_as_a_risk() -> None:
    code = (
        "module top(input a, input b, input ea, input eb, output wire y); "
        "assign y = ea ? a : 1'bz; assign y = eb ? b : 1'bz; endmodule"
    )
    assert _reports(code) == (0, 1)


def test_a_signal_with_one_continuous_driver_is_not_reported() -> None:
    assert _reports("module top(input a, output wire y); assign y = a; endmodule") == (0, 0)
