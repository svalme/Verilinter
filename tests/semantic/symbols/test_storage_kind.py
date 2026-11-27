"""A declared signal is a net or a variable according to its declaration; slang's own answer is the reference."""
from __future__ import annotations

import pyslang
import pytest

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

ANSI_PORT_LISTS = [
    "input a", "input [3:0] a", "input wire a", "input logic a", "input var a", "input reg a", "input int a",
    "input t_l a", "input tri a", "input uwire a", "inout a", "inout logic a", "output a", "output [1:0] a",
    "output reg a", "output logic a", "output wire a", "output var logic a", "output t_l a",
    "input logic a, b", "input a, b", "input wire a, logic b", "output reg a, b", "input logic a, output b",
    "input [3:0] a, b", "input wire a, b", "output wire a, b",
]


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


@pytest.mark.parametrize("ports", ANSI_PORT_LISTS)
def test_an_ansi_port_is_a_net_or_a_variable_as_slang_says(ports: str) -> None:
    source = f"typedef logic t_l;\nmodule m({ports});\nendmodule"
    expected = _slang_kinds(source)
    ours = _our_kinds(source)
    assert {name: ours[name] for name in expected} == expected


@pytest.mark.parametrize(
    ("declaration", "expected"),
    [("wire w;", "net"), ("tri w;", "net"), ("logic w;", "variable"), ("reg w;", "variable"), ("int w;", "variable")],
)
def test_a_signal_declared_in_the_body_is_a_net_or_a_variable(declaration: str, expected: str) -> None:
    assert _our_kinds(f"module m;\n{declaration}\nendmodule")["w"] == expected


@pytest.mark.parametrize(
    ("body", "expected"),
    [("input a;", "net"), ("input wire a;", "net"), ("input reg a;", "variable"), ("output a;", "net"),
     ("output reg a;", "variable"), ("output logic a;", "variable"), ("input a; wire a;", "net"),
     ("output a; reg a;", "variable"), ("output a; logic a;", "variable"), ("input a; reg a;", "variable")],
)
def test_a_non_ansi_port_is_a_net_or_a_variable_as_slang_says(body: str, expected: str) -> None:
    source = f"module m(a);\n{body}\nendmodule"
    assert _slang_kinds(source)["a"] == expected
    assert _our_kinds(source)["a"] == expected
