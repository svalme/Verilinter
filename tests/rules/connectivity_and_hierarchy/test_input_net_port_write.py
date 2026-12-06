"""INPUT_NET_PORT_WRITE and NO_INPUT_PORT_WRITE split the writes to an input port by what the standard says: any write to
an input variable and a procedural write to an input net are rejected, a continuous write to an input net is coerced to
an inout port with a warning. With the kind omitted an input port is a net, whatever its data type."""
from __future__ import annotations

import pytest

from src.pkg.vocabulary.symbols.port_direction import PortDirection
from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.rules.connectivity_and_hierarchy.drivers.input_net_port_write import InputNetPortWriteRule
from src.pkg.rules.connectivity_and_hierarchy.drivers.no_input_port_write import NoInputPortWriteRule
from src.pkg.semantic.symbol import Symbol
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

CONTINUOUS = "assign a = 1'b0; assign y = a;"
PROCEDURAL = "always @* begin a = 1'b0; y = a; end"

# (module text, NO_INPUT_PORT_WRITE findings, INPUT_NET_PORT_WRITE findings)
CASES = {
    "continuous write to input wire": (f"module m(input wire a, output wire y); {CONTINUOUS} endmodule", 0, 1),
    "continuous write to input with no kind": (f"module m(input a, output wire y); {CONTINUOUS} endmodule", 0, 1),
    "continuous write to input logic (a net)": (f"module m(input logic a, output wire y); {CONTINUOUS} endmodule", 0, 1),
    "continuous write to input reg (a net)": (f"module m(input reg a, output wire y); {CONTINUOUS} endmodule", 0, 1),
    "continuous write to input var": (f"module m(input var logic a, output wire y); {CONTINUOUS} endmodule", 1, 0),
    "procedural write to input wire": (f"module m(input wire a, output reg y); {PROCEDURAL} endmodule", 1, 0),
    "procedural write to input logic": (f"module m(input logic a, output reg y); {PROCEDURAL} endmodule", 1, 0),
    "procedural write to input var": (f"module m(input var logic a, output reg y); {PROCEDURAL} endmodule", 1, 0),
    "both kinds of write to an input net": (
        "module m(input wire a, output reg y); assign a = 1'b0; always @* y = a; initial a = 1'b0; endmodule", 1, 1),
    "input declared in the port list and as a variable below": (
        "module m(a, y); input a; reg a; output reg y; always @* begin a = 1'b0; y = a; end endmodule", 1, 0),
    "input net declared in the port list": (
        f"module m(a, y); input a; output wire y; {CONTINUOUS} endmodule", 0, 1),
    "read only": ("module m(input wire a, output wire y); assign y = a; endmodule", 0, 0),
    "declared default value is not a write": ("module m(input logic a = 1'b0, output wire y); assign y = a; endmodule", 0, 0),
}


def _reports(source: str) -> tuple[int, int]:
    symbol_table = SymbolTable()
    tree = parse_text(source)
    Walker(dispatch).walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    return len(NoInputPortWriteRule().run(symbol_table)), len(InputNetPortWriteRule().run(symbol_table))


@pytest.mark.parametrize("name", sorted(CASES))
def test_a_write_to_an_input_port_goes_to_the_rule_for_what_the_standard_says(name: str) -> None:
    source, rejected, accepted = CASES[name]
    assert _reports(source) == (rejected, accepted)


def test_a_port_whose_declaration_does_not_say_has_only_its_procedural_writes_rejected() -> None:
    symbol_table = SymbolTable()
    symbol = Symbol(name="a", kind="variable")
    symbol.is_port = True
    symbol.port_direction = PortDirection.INPUT
    symbol.add_declaration({"line": 1, "col": 1})
    symbol.add_use({"line": 2, "col": 1}, write=True)
    symbol_table.global_scope.define(symbol)
    assert (len(NoInputPortWriteRule().run(symbol_table)), len(InputNetPortWriteRule().run(symbol_table))) == (0, 1)
