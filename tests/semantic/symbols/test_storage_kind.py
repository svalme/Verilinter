"""A declared signal is a net or a variable according to its declaration. The port rules are the standard's: with the
kind omitted an input or inout port is a net of the default net type whatever its data type, an output port is a net
for an implicit data type and a variable for an explicit one, `var` and `ref` make a variable. slang differs for an
input port with an explicit data type and no `var` (it makes a variable); the standard overrides slang."""
from __future__ import annotations

import pyslang
import pytest

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

# port list -> kind of port `a` (and `b` where the list has two), as the standard's rules for an ANSI header give
ANSI_PORT_LISTS = {
    "input a": ("net", None),
    "input [3:0] a": ("net", None),
    "input wire a": ("net", None),
    "input logic a": ("net", None),
    "input var a": ("variable", None),
    "input reg a": ("net", None),
    "input int a": ("net", None),
    "input t_l a": ("net", None),
    "input tri a": ("net", None),
    "input uwire a": ("net", None),
    "inout a": ("net", None),
    "inout logic a": ("net", None),
    "output a": ("net", None),
    "output [1:0] a": ("net", None),
    "output reg a": ("variable", None),
    "output logic a": ("variable", None),
    "output wire a": ("net", None),
    "output var logic a": ("variable", None),
    "output t_l a": ("variable", None),
    "input logic a, b": ("net", "net"),
    "input a, b": ("net", "net"),
    "input wire a, logic b": ("net", "net"),
    "output reg a, b": ("variable", "variable"),
    "input logic a, output b": ("net", "net"),
    "input [3:0] a, b": ("net", "net"),
    "input wire a, b": ("net", "net"),
    "output wire a, b": ("net", "net"),
}
# the ports whose kind slang gives differently from the standard: an input with an explicit data type and no `var`
SLANG_DIFFERS = {
    "input logic a", "input reg a", "input int a", "input t_l a", "input logic a, b", "input wire a, logic b",
    "input logic a, output b",
}


def _our_kinds(source: str) -> dict[str, str | None]:
    symbol_table = SymbolTable()
    tree = parse_text(source)
    Walker(dispatch).walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    kinds: dict[str, str | None] = {}
    for scope in symbol_table.scopes:
        for symbol in scope.symbols.values():
            kinds[symbol.name] = symbol.storage_kind
    return kinds


def _slang_kinds(source: str) -> dict[str, str]:
    compilation = pyslang.Compilation()
    compilation.addSyntaxTree(pyslang.SyntaxTree.fromText(source))
    compilation.getAllDiagnostics()
    body = compilation.getRoot().topInstances[0].body
    return {port.name: str(port.internalSymbol.kind).split(".")[-1].lower() for port in body.portList}


def _source(ports: str) -> str:
    return f"typedef logic t_l;\nmodule m({ports});\nendmodule"


@pytest.mark.parametrize("ports", sorted(ANSI_PORT_LISTS))
def test_an_ansi_port_is_a_net_or_a_variable_as_the_standard_says(ports: str) -> None:
    first, second = ANSI_PORT_LISTS[ports]
    ours = _our_kinds(_source(ports))
    assert ours["a"] == first
    if second is not None:
        assert ours["b"] == second


def test_slang_differs_from_the_standard_only_where_an_input_has_an_explicit_data_type() -> None:
    differing = set()
    for ports in ANSI_PORT_LISTS:
        slang = _slang_kinds(_source(ports))
        ours = _our_kinds(_source(ports))
        if any(slang[name] != ours[name] for name in slang):
            differing.add(ports)
    assert differing == SLANG_DIFFERS


@pytest.mark.parametrize(
    ("declaration", "expected"),
    [("wire w;", "net"), ("tri w;", "net"), ("logic w;", "variable"), ("reg w;", "variable"), ("int w;", "variable")],
)
def test_a_signal_declared_in_the_body_is_a_net_or_a_variable(declaration: str, expected: str) -> None:
    assert _our_kinds(f"module m;\n{declaration}\nendmodule")["w"] == expected


@pytest.mark.parametrize(
    ("body", "expected"),
    [("input a;", "net"), ("input wire a;", "net"), ("input reg a;", "net"), ("output a;", "net"),
     ("output reg a;", "variable"), ("output logic a;", "variable"), ("input a; wire a;", "net"),
     ("output a; reg a;", "variable"), ("output a; logic a;", "variable"), ("input a; reg a;", "variable")],
)
def test_a_non_ansi_port_is_a_net_or_a_variable_by_the_same_rule(body: str, expected: str) -> None:
    # the standard states the rule for the ANSI header; it is applied to a non-ANSI declaration by analogy
    assert _our_kinds(f"module m(a);\n{body}\nendmodule")["a"] == expected
