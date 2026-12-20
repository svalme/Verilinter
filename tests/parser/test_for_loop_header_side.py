"""The cached question of which side of its nearest `for` loop a node is on gives the answer of the climbs it replaced.

`_old_by_identity` is the climb of the latch scan and `_old_by_range` the climb of the blocking-assignment check, copied
here as the references. Both are compared with the new fact on every node of a design that holds each place a node can
hang from: the init, stop and step clauses, the body, nested loops, a loop generate and code with no loop."""
from __future__ import annotations

import pytest

from src.pkg.parser.node_access import kind_of
from src.pkg.parser.parse import parse_text
from src.pkg.parser.syntax import syntax_children, syntax_in_for_loop_header
from src.pkg.parser.syntax_kinds import FOR_LOOP_STATEMENT_KIND

SOURCE = """
module top(input logic clk, input logic [3:0] a, output logic [3:0] y);
  logic [3:0] r, s;
  genvar g;
  for (g = 0; g < 2; g = g + 1) begin : gen
    assign s[g] = a[g];
  end
  always_comb begin
    int k, m;
    r = a;
    for (k = 0; k < 4; k = k + 1) begin
      r[k] = a[k];
      for (m = k; m < 4; m++) begin
        r[m] = ~a[m];
        if (m == 2) r = r + 1;
      end
      s = r;
    end
    for (int q = 0, p = 1; q < 2; q++, p += 2)
      s[q] = a[p];
    for (;;) break;
  end
  always_ff @(posedge clk) begin
    for (int j = 0; j < 2; j++) y[j] <= a[j];
    y <= a;
  end
  assign y = r + s;
endmodule
"""


def _old_by_identity(node: object) -> bool:
    child = node
    seen: set[int] = set()
    while id(child) not in seen:
        seen.add(id(child))
        parent = getattr(child, "parent", None)
        if parent is None:
            return False
        if kind_of(parent) == FOR_LOOP_STATEMENT_KIND:
            return child is not getattr(parent, "statement", None)
        child = parent
    return False


def _old_by_range(node: object) -> bool:
    ancestor = getattr(node, "parent", None)
    while ancestor is not None:
        if kind_of(ancestor) == FOR_LOOP_STATEMENT_KIND:
            statement = getattr(ancestor, "statement", None)
            if statement is None:
                return False
            s_range = getattr(statement, "sourceRange", None) or getattr(statement, "range", None)
            n_range = getattr(node, "range", None) or getattr(node, "sourceRange", None)
            if not (s_range and n_range):
                return False
            return not (n_range.start.offset >= s_range.start.offset and n_range.end.offset <= s_range.end.offset)
        ancestor = getattr(ancestor, "parent", None)
    return False


def _has_real_range(node: object) -> bool:
    n_range = getattr(node, "range", None) or getattr(node, "sourceRange", None)
    start = getattr(n_range, "start", None)
    return start is not None and start.offset < 2**32


def _all_nodes(root: object) -> list[object]:
    nodes, pending = [], [root]
    while pending:
        node = pending.pop()
        nodes.append(node)
        pending.extend(syntax_children(node))
    return nodes


@pytest.fixture(scope="module")
def nodes() -> list[object]:
    found = _all_nodes(parse_text(SOURCE).root)
    assert len(found) > 200
    return found


def test_the_fact_matches_both_old_climbs_on_every_node(nodes: list[object]) -> None:
    cache: dict[object, object] = {}
    answers = set()
    for node in nodes:
        by_identity = _old_by_identity(node)
        if _has_real_range(node):  # a list node has no source range, which the range climb reads as a position
            assert _old_by_range(node) == by_identity
        assert syntax_in_for_loop_header(node) == by_identity
        assert syntax_in_for_loop_header(node, cache) == by_identity
        assert syntax_in_for_loop_header(node, cache) == by_identity
        answers.add(by_identity)
    assert answers == {True, False}
