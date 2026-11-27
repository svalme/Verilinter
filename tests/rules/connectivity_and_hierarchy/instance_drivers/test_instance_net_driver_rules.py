"""The instance driver rules split by what the connected signal is: a variable rejects a second driver, a net
resolves continuous drivers."""
from __future__ import annotations

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.resolvers.instance_effects import apply_instance_port_effects
from src.pkg.rules.connectivity_and_hierarchy.drivers.instance_output_driver_conflict import (
    InstanceOutputDriverConflictRule,
)
from src.pkg.rules.connectivity_and_hierarchy.drivers.instance_output_net_driver_conflict import (
    InstanceOutputNetDriverConflictRule,
)
from src.pkg.rules.connectivity_and_hierarchy.drivers.multiple_instance_driver_conflict import (
    MultipleInstanceDriverConflictRule,
)
from src.pkg.rules.connectivity_and_hierarchy.drivers.multiple_instance_net_drivers import (
    MultipleInstanceNetDriversRule,
)
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

SUB = "module sub(output wire out); endmodule\n"


def _reports(code: str) -> dict[str, int]:
    symbol_table = SymbolTable()
    tree = parse_text(code)
    Walker(dispatch).walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    apply_instance_port_effects(symbol_table)
    rules = (
        InstanceOutputDriverConflictRule(),
        InstanceOutputNetDriverConflictRule(),
        MultipleInstanceDriverConflictRule(),
        MultipleInstanceNetDriversRule(),
    )
    counts = {rule.code: len(rule.run(symbol_table)) for rule in rules}
    return {code: count for code, count in counts.items() if count}


def test_an_instance_output_and_an_assign_on_a_wire_are_resolved() -> None:
    code = SUB + "module top(input a); wire x; assign x = a; sub u(.out(x)); endmodule"
    assert _reports(code) == {"INSTANCE_OUTPUT_NET_DRIVER_CONFLICT": 1}


def test_an_instance_output_and_an_assign_on_a_variable_are_illegal() -> None:
    code = SUB + "module top(input a); logic x; assign x = a; sub u(.out(x)); endmodule"
    assert _reports(code) == {"INSTANCE_OUTPUT_DRIVER_CONFLICT": 1}


def test_an_instance_output_and_a_procedural_write_on_a_wire_are_illegal() -> None:
    code = SUB + "module top(input clk); wire x; always @(posedge clk) x = 1'b1; sub u(.out(x)); endmodule"
    assert _reports(code) == {"INSTANCE_OUTPUT_DRIVER_CONFLICT": 1}


def test_two_instances_on_a_wire_are_resolved() -> None:
    code = SUB + "module top; wire x; sub u1(.out(x)); sub u2(.out(x)); endmodule"
    assert _reports(code) == {"MULTIPLE_INSTANCE_NET_DRIVERS": 1}


def test_two_instances_on_a_variable_are_illegal() -> None:
    code = SUB + "module top; logic x; sub u1(.out(x)); sub u2(.out(x)); endmodule"
    assert _reports(code) == {"MULTIPLE_INSTANCE_DRIVER_CONFLICT": 1}


def test_a_net_port_of_the_parent_is_a_net() -> None:
    code = SUB + "module top(output wire x); sub u1(.out(x)); sub u2(.out(x)); endmodule"
    assert _reports(code) == {"MULTIPLE_INSTANCE_NET_DRIVERS": 1}


def test_a_variable_port_of_the_parent_is_a_variable() -> None:
    code = SUB + "module top(output logic x); sub u1(.out(x)); sub u2(.out(x)); endmodule"
    assert _reports(code) == {"MULTIPLE_INSTANCE_DRIVER_CONFLICT": 1}
