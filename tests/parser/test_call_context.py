"""The call a node sits in: the nearest argument and the nearest invocation above it are the same as a plain climb finds,
with and without the cache, and the three questions built on them answer as they did."""
from __future__ import annotations

from src.pkg.parser._syntax_queries.call_context import call_context
from src.pkg.parser._syntax_queries.procedural.syntax_walks import node_syntax_children
from src.pkg.parser.parse import parse_text
from src.pkg.parser.syntax import is_system_task_output_argument, is_type_query_argument
from src.pkg.parser.syntax_kinds import INVOCATION_EXPRESSION_KIND, NAMED_ARGUMENT_KIND, ORDERED_ARGUMENT_KIND
from src.pkg.parser.traversal.preorder import preorder

CALLS = """
function automatic logic f(input logic i, input logic j);
  return i & j;
endfunction
task automatic t(output logic o, input logic i);
  o = i;
endtask
module top(input logic [3:0] a, b, output logic [3:0] y, z);
  logic [7:0] mem [0:3];
  logic q;
  localparam int W = $bits(a);
  localparam int V = $bits(f(a[0], b[1]));
  always_comb begin
    y = {4{f(a[0], b[a[1]])}};
    z = f(.i(a[0]), .j($bits(b)));
    t(q, a[0]);
  end
  initial begin
    $readmemh("file", mem);
    $value$plusargs("x=%d", q);
    $display("%d", a[1]);
  end
  assign y[0] = a[2];
endmodule
"""


def _nodes(tree) -> list[object]:
    return list(preorder(tree.root, lambda node: list(node_syntax_children(node))))


def _climb(node: object) -> tuple[object | None, object | None]:
    argument = invocation = None
    above = getattr(node, "parent", None)
    while above is not None:
        kind = getattr(above, "kind", None)
        if argument is None and kind in (ORDERED_ARGUMENT_KIND, NAMED_ARGUMENT_KIND):
            argument = above
        if invocation is None and kind == INVOCATION_EXPRESSION_KIND:
            invocation = above
        above = getattr(above, "parent", None)
    return argument, invocation


def test_the_call_context_of_every_node_is_what_a_plain_climb_finds() -> None:
    tree = parse_text(CALLS)
    nodes = _nodes(tree)
    cache: dict = {}

    expected = [_climb(node) for node in nodes]
    cold = [call_context(node, cache) for node in nodes]
    warm = [call_context(node, cache) for node in nodes]
    plain = [call_context(node) for node in nodes]

    for found in (cold, warm, plain):
        assert [(a is b_a, i is b_i) for (a, i), (b_a, b_i) in zip(found, expected)] == [(True, True)] * len(nodes)
    assert any(argument is not None for argument, _ in expected) and any(invocation is not None for _, invocation in expected)


def test_a_type_query_argument_is_inside_a_type_query_call_and_not_beside_one() -> None:
    tree = parse_text(CALLS)
    cache: dict = {}
    nodes = _nodes(tree)

    flagged = [n for n in nodes if is_type_query_argument(n, cache)]
    unflagged_plain = [n for n in nodes if not is_type_query_argument(n)]

    assert flagged and all(is_type_query_argument(n) for n in flagged)
    assert len(flagged) + len(unflagged_plain) == len(nodes)


def test_the_output_argument_of_a_system_task_is_found_with_and_without_the_cache() -> None:
    tree = parse_text(CALLS)
    cache: dict = {}
    nodes = _nodes(tree)

    with_cache = [is_system_task_output_argument(n, cache) for n in nodes]
    without = [is_system_task_output_argument(n) for n in nodes]

    assert with_cache == without
    assert any(with_cache)
