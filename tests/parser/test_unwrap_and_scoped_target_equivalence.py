"""`unwrap_parentheses` and the scoped-name target check answer as they did before they skipped the record of visited nodes.

Both build a record of visited nodes to end on a chain that loops back. An expression that is not wrapped, and a name whose
parent is not a segment of a path, have no chain, so they are answered before the record is built. The references below are
the versions that always build it, compared at every node of a source with wrapped and unwrapped expressions and paths."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.parser._syntax_queries.expressions.operand_shapes import unwrap_parentheses
from src.pkg.parser._syntax_queries.procedural.syntax_walks import syntax_children
from src.pkg.parser._syntax_queries.structural_name_predicates import _is_scoped_name_target
from src.pkg.parser.node_access import kind_of
from src.pkg.parser.parse import parse_file
from src.pkg.parser.syntax_kinds import (
    DEFPARAM_ASSIGNMENT_KIND,
    DISABLE_STATEMENT_KIND,
    NAMED_TYPE_KIND,
    PARENTHESIZED_EXPRESSION_KIND,
    SCOPED_NAME_KIND,
    SIMPLE_PROPERTY_EXPR_KIND,
    SIMPLE_SEQUENCE_EXPR_KIND,
)
from src.pkg.parser.traversal.preorder import preorder
from src.pkg.parser.traversal.visited_once import VisitedOnce

SOURCE = """
package pk; typedef logic [3:0] word_t; endpackage
module leaf #(parameter P = 1) (input logic a); endmodule
module top(input logic clk, input logic [3:0] a, b, output logic [3:0] y);
  defparam u.P = 2;
  leaf u(.a(a[0]));
  pk::word_t w;
  word_t v;
  assign y = ((a + (b))) ? (a) : ((b));
  property p; @(posedge clk) (a[0]) |-> (b[0]); endproperty
  assert property (p);
  sequence s; (a[0]) ##1 ((b[0])); endsequence
  initial begin : blk
    disable blk;
    disable top.blk;
    y = ((a)) & b;
  end
endmodule
"""


def _unwrap_always_recording(expr: object) -> object:
    seen = VisitedOnce()
    while expr is not None and seen.first_time(expr):
        kind = kind_of(expr)
        if kind == PARENTHESIZED_EXPRESSION_KIND:
            inner = getattr(expr, "expression", None)
        elif kind in (SIMPLE_PROPERTY_EXPR_KIND, SIMPLE_SEQUENCE_EXPR_KIND):
            inner = getattr(expr, "expr", None)
        else:
            break
        if inner is None:
            break
        expr = inner
    return expr


def _target_always_recording(raw: object, owner_kind: object, field: str = "name") -> bool:
    node = getattr(raw, "parent", None)
    seen = VisitedOnce()
    while node is not None and kind_of(node) == SCOPED_NAME_KIND and seen.first_time(node):
        parent = getattr(node, "parent", None)
        if kind_of(parent) == owner_kind and getattr(parent, field, None) is node:
            return True
        node = parent
    return kind_of(node) == owner_kind and getattr(node, field, None) is raw


@pytest.fixture(scope="module")
def nodes(tmp_path_factory: pytest.TempPathFactory) -> list[object]:
    path: Path = tmp_path_factory.mktemp("src") / "design.sv"
    path.write_text(SOURCE, encoding="utf-8")
    return list(preorder(parse_file(str(path)).root, syntax_children))


def test_unwrap_parentheses_agrees_at_every_node(nodes: list[object]) -> None:
    wrapped = [node for node in nodes if kind_of(node) == PARENTHESIZED_EXPRESSION_KIND]
    assert len(wrapped) >= 6, "the source did not reach wrapped expressions"
    for node in nodes:
        assert unwrap_parentheses(node) is _unwrap_always_recording(node)
    assert unwrap_parentheses(None) is None


def test_the_scoped_name_target_check_agrees_at_every_node(nodes: list[object]) -> None:
    hits = 0
    for owner_kind in (DEFPARAM_ASSIGNMENT_KIND, DISABLE_STATEMENT_KIND, NAMED_TYPE_KIND):
        for node in nodes:
            expected = _target_always_recording(node, owner_kind)
            hits += expected
            assert _is_scoped_name_target(node, owner_kind) is expected
    assert hits >= 4, "the source did not reach each kind of target"
