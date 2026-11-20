"""A finding's position: written code is reported where it is written, a macro argument where it is written at
the use, and code from a macro body at the macro use, with the macro and the place in its body named.
Lines and columns count from 1."""
from __future__ import annotations

import pyslang as sl

from src.pkg.parser._syntax_queries.shared import node_location, token_location

SOURCE = r"""`timescale 1ns/1ps
`define INNER(x) wire x;
`define OUTER(n) `INNER(n) \
  initial begin : blk_``n $display("hi"); end
`define PUT(sig, val) assign sig = val;
module m (input logic a_i, output logic y_o);
  wire plain;
  `OUTER(w1)
  `PUT(y_o, a_i)
endmodule
"""


def _tree() -> sl.SyntaxTree:
    return sl.SyntaxTree.fromText(SOURCE, "m.sv")


def _nodes(tree: sl.SyntaxTree, kind: str) -> list:
    found: list = []

    def walk(node) -> None:
        if node.kind.name == kind:
            found.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return found


def _identifier_tokens(tree: sl.SyntaxTree, name: str) -> list:
    found: list = []

    def walk(node) -> None:
        for child in node:
            if isinstance(child, sl.Token):
                if child.kind.name == "Identifier" and child.valueText == name:
                    found.append(child)
            elif child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return found


def test_written_code_is_reported_where_it_is_written_and_has_no_expansion() -> None:
    tree = _tree()
    plain = next(n for n in _nodes(tree, "NetDeclaration") if "plain" in str(n))
    location = node_location(plain, tree)
    assert location is not None
    assert (location["line"], location["col"]) == (7, 3)
    assert "expansion" not in location


def test_code_in_a_macro_body_is_reported_at_the_use_and_names_the_macro_and_the_body_place() -> None:
    tree = _tree()
    initial = _nodes(tree, "InitialBlock")[0]
    location = node_location(initial, tree)
    assert location is not None
    assert (location["line"], location["col"]) == (8, 3)  # the use of `OUTER`
    expansion = location["expansion"]
    assert expansion["macro"] == "OUTER"
    assert expansion["line"] in (3, 4)  # inside the body of OUTER, which starts on the define line


def test_a_nested_macro_names_the_macro_whose_body_holds_the_code_and_the_outermost_use() -> None:
    tree = _tree()
    declaration = next(n for n in _nodes(tree, "NetDeclaration") if "w1" in str(n))
    location = node_location(declaration, tree)
    assert location is not None
    assert (location["line"], location["col"]) == (8, 3)
    assert location["expansion"]["macro"] == "INNER"
    assert location["expansion"]["line"] == 2


def test_a_token_from_a_macro_argument_is_reported_where_it_is_written_at_the_use() -> None:
    tree = _tree()
    token = _identifier_tokens(tree, "y_o")[-1]  # the argument of `PUT(y_o, a_i)`
    location = token_location(token, tree)
    assert location is not None
    assert (location["line"], location["col"]) == (9, 8)
    assert "expansion" not in location
