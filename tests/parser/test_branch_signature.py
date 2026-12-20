"""The branch signature of a node: the same with and without the cache, and worked out once per step up."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze
from src.pkg.parser._syntax_queries.procedural.syntax_walks import node_syntax_children
from src.pkg.parser.parse import parse_text
from src.pkg.parser.syntax import branch_exclusivity_signature
from src.pkg.parser.traversal.preorder import preorder
from tests.support.designs import else_if_chain
from tests.support.pass_counting import count_calls

MIXED = """
module top #(parameter int P = 1)(input logic [1:0] sel, input logic a, b, rst, output logic y, z, w);
  always_comb begin
    if (sel == 2'd0) y = a;
    else if (sel == 2'd1) y = b;
    else begin
      case (sel)
        2'd2: y = a;
        2'd3: begin if (rst) y = b; else y = a; end
        default: y = 1'b0;
      endcase
    end
  end
  if (P == 1) begin : g_one
    assign z = a;
    if (P > 0) begin : g_inner
      assign w = b;
    end else begin : g_inner_off
      assign w = a;
    end
  end else begin : g_other
    assign z = b;
    assign w = a;
  end
  case (P)
    1: begin : c_one assign z = a; end
    default: begin : c_other assign z = b; end
  endcase
endmodule
"""


def _all_nodes(tree) -> list[object]:
    return list(preorder(tree.root, lambda node: list(node_syntax_children(node))))


def _signatures(tree, cache) -> tuple[list, dict]:
    registry: dict = {}
    result = [branch_exclusivity_signature(node, tree, construct_registry=registry, cache=cache) for node in _all_nodes(tree)]
    return result, registry


def test_the_signature_of_every_node_is_the_same_with_and_without_the_cache() -> None:
    tree = parse_text(MIXED)

    plain, plain_registry = _signatures(tree, None)
    cached, cached_registry = _signatures(tree, {})

    assert cached == plain
    assert any(len(signature) >= 2 for signature in plain)  # the design nests constructs
    assert cached_registry == plain_registry
    assert list(cached_registry) == list(plain_registry)  # the registry fills in the same order


def test_a_second_ask_for_a_node_is_answered_from_the_cache() -> None:
    tree = parse_text(MIXED)
    cache: dict = {}
    nodes = _all_nodes(tree)
    first = [branch_exclusivity_signature(node, tree, cache=cache) for node in nodes]

    again = count_calls(
        lambda: [branch_exclusivity_signature(node, tree, cache=cache) for node in nodes],
        ["branches.py:_construct_identity", "branches.py:_branch_link"],
    )

    assert again == {"branches.py:_construct_identity": 0, "branches.py:_branch_link": 0}
    assert [branch_exclusivity_signature(node, tree, cache=cache) for node in nodes] == first


def _identity_calls(root: Path, branches: int) -> int:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(else_if_chain(branches).encode("utf-8"))
    names = ["branches.py:_construct_identity"]
    return count_calls(lambda: analyze([path], jobs=1, use_cache=False), names)[names[0]]


def test_the_identity_of_a_construct_is_worked_out_once_per_link_of_an_else_if_chain(tmp_path: Path) -> None:
    # every branch of the chain reads signals, and branch k sits k levels below the head of the chain; the walk up
    # from a use must not start again at the root for each use
    eight, sixteen, thirty_two = (_identity_calls(tmp_path / f"n{n}", n) for n in (8, 16, 32))

    assert thirty_two - sixteen == 2 * (sixteen - eight), (eight, sixteen, thirty_two)
    assert thirty_two < 32 * 16, thirty_two  # the quadratic count for a chain of 32 was 1,584
