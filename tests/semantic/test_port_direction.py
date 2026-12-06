"""A port's direction is a `PortDirection`, from the keyword to the stored registry, and stores as the same text."""
from __future__ import annotations

import pytest

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.resolvers.module_resolver import ModuleResolver
from src.pkg.semantic.models import stored_port_direction
from src.pkg.vocabulary.symbols.port_direction import DRIVING_DIRECTIONS, READING_DIRECTIONS, PortDirection
from src.pkg.semantic.module_registry import record_module_ports
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

SOURCE = """
module m (input logic a, b, output logic y, inout wire z, input logic c);
  function automatic int f(input int p, q, output int r, ref int s); return p; endfunction
endmodule
"""


def _table() -> SymbolTable:
    tree = parse_text(SOURCE)
    symbol_table = SymbolTable()
    Walker(dispatch).walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    return symbol_table


def test_each_port_of_a_module_has_the_direction_of_its_keyword_or_of_the_port_before_it() -> None:
    ports = ModuleResolver(_table()).ports("m")

    assert ports == [
        ("a", PortDirection.INPUT), ("b", PortDirection.INPUT), ("y", PortDirection.OUTPUT),
        ("z", PortDirection.INOUT), ("c", PortDirection.INPUT),
    ]
    assert all(isinstance(direction, PortDirection) for _name, direction in ports)


def test_the_formals_of_a_function_have_their_directions_and_the_result_is_an_output() -> None:
    scope = ModuleResolver(_table()).scope("m")
    function = next(child for child in scope.children if child.name == "f")

    directions = {symbol.name: symbol.port_direction for symbol in function.symbols.values() if symbol.is_port}

    assert directions["p"] is PortDirection.INPUT and directions["q"] is PortDirection.INPUT
    assert directions["r"] is PortDirection.OUTPUT and directions["s"] is PortDirection.REF
    assert directions["f"] is PortDirection.OUTPUT


def test_a_direction_read_from_the_registry_is_a_member() -> None:
    registry: dict = {}
    record_module_ports("a.sv", {"m": [("a", PortDirection.INPUT), ("x", None)]}, registry)
    table = SymbolTable()
    table.module_ports = {"m": [{"file": "a.sv", "ports": [{"name": "a", "direction": "output"}, {"name": "x", "direction": None}]}]}

    assert ModuleResolver(table).ports("m") == [("a", PortDirection.OUTPUT), ("x", None)]
    assert registry["m"][0]["ports"][0]["direction"] == "input"


def test_the_direction_sets_name_the_directions_that_write_and_read_a_port() -> None:
    assert DRIVING_DIRECTIONS == {PortDirection.OUTPUT, PortDirection.INOUT}
    assert READING_DIRECTIONS == {PortDirection.INPUT, PortDirection.INOUT, PortDirection.REF}


def test_stored_text_is_parsed_and_an_unknown_direction_is_rejected() -> None:
    assert stored_port_direction("inout") is PortDirection.INOUT and stored_port_direction(None) is None
    with pytest.raises(ValueError):
        stored_port_direction("sideways")
