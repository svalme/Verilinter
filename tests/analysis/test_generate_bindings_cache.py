"""The values of the enclosing generate loops of a node: the same with and without the cache, and worked out once per
generate block and not once per write inside it."""
from __future__ import annotations

from src.pkg.analysis.structures.generate_loops import generate_bindings
from src.pkg.parser._syntax_queries.procedural.syntax_walks import node_syntax_children
from src.pkg.parser.parse import parse_text
from src.pkg.parser.traversal.preorder import preorder
from tests.support.pass_counting import count_calls

NESTED = """
module top(input logic [3:0] a, output logic [3:0] y, z, w);
  for (genvar i = 0; i < 3; i++) begin : g
    for (genvar j = 0; j < 2; j++) begin : h
      assign y[i] = a[j];
      if (i == 1) begin : only_one
        assign z[j] = a[i];
      end else begin : others
        assign w[j] = a[0];
      end
    end
  end
  case (2)
    1: begin : c_one assign z[0] = a[0]; end
    2: begin : c_two assign w[0] = a[1]; end
    default: begin : c_default assign z[1] = a[2]; end
  endcase
  assign y[3] = a[3];
endmodule
"""


def _nodes(tree) -> list[object]:
    return list(preorder(tree.root, lambda node: list(node_syntax_children(node))))


def test_the_bindings_of_every_node_are_the_same_with_and_without_the_cache() -> None:
    tree = parse_text(NESTED)
    nodes = _nodes(tree)
    cache: dict = {}

    plain = [generate_bindings(node, None) for node in nodes]
    cached = [generate_bindings(node, None, cache) for node in nodes]
    again = [generate_bindings(node, None, cache) for node in nodes]

    assert cached == plain == again
    assert any(len(bindings or []) == 6 for bindings in plain)  # inside both loops: 3 by 2 values
    assert any(bindings == [] for bindings in plain)  # a branch that no value selects


def _block_with_writes(writes: int) -> str:
    body = "".join(f"      assign y[{k}] = a[i];\n" for k in range(writes))
    return (
        "module top(input logic [7:0] a, output logic [7:0] y);\n"
        "  for (genvar i = 0; i < 4; i++) begin : g\n" + body + "  end\nendmodule\n"
    )


def _count(source: str, cache) -> int:
    tree = parse_text(source)
    targets = [node for node in _nodes(tree) if getattr(getattr(node, "kind", None), "name", "") == "IdentifierName"]
    return count_calls(
        lambda: [generate_bindings(node, None, cache) for node in targets], ["generate_loops.py:_evaluate_chain"]
    )["generate_loops.py:_evaluate_chain"]


def test_the_loops_of_one_generate_block_are_evaluated_once_for_all_its_writes() -> None:
    source = _block_with_writes(6)

    without = _count(source, None)
    with_cache = _count(source, {})

    assert with_cache < without
    assert with_cache <= 3  # the chains of the module, of the loop and of what lies outside the loop
