"""The place of a conditional statement in its else-if chain, its head, and whether an earlier link has a block: the same
with and without the cache, and worked out once per link."""
from __future__ import annotations

from src.pkg.parser.parse import parse_text
from src.pkg.parser._syntax_queries.procedural.syntax_walks import node_syntax_children
from src.pkg.parser.syntax import (
    chain_head_of_branch_block,
    else_if_chain_position,
    is_block_statement,
    is_conditional_statement,
    is_later_branch_block_of_chain,
)
from src.pkg.parser.traversal.preorder import preorder

DESIGN = """
module top(input logic [3:0] sel, input logic a, b, output logic y, z);
  always_comb begin
    if (sel == 4'd0) begin y = a; end
    else if (sel == 4'd1) y = b;
    else if (sel == 4'd2) begin y = a; end
    else if (sel == 4'd3) y = b;
    else begin
      if (a) y = a; else if (b) y = b; else y = 1'b0;
    end
    if (a) z = a; else z = b;
    if (a) begin z = a; end
    else begin if (b) begin z = b; end end
  end
endmodule
"""


def _nodes(tree) -> list[object]:
    return list(preorder(tree.root, lambda node: list(node_syntax_children(node))))


def _where(raw) -> int | None:
    return None if raw is None else raw.sourceRange.start.offset


def _answers(tree, cache) -> list[tuple]:
    answers = []
    for node in _nodes(tree):
        if is_conditional_statement(node):
            answers.append(("position", _where(node), else_if_chain_position(node, cache=cache)))
        if is_block_statement(node):
            answers.append(("head", _where(node), _where(chain_head_of_branch_block(node, cache=cache))))
            answers.append(("later", _where(node), is_later_branch_block_of_chain(node, cache=cache)))
    return answers


def test_the_answers_are_the_same_with_and_without_the_cache() -> None:
    tree = parse_text(DESIGN)

    plain = _answers(tree, None)
    cached = _answers(tree, {})

    assert cached == plain
    positions = {answer[2] for answer in plain if answer[0] == "position"}
    assert {1, 2, 3, 4} <= positions  # the first chain has four links
    assert any(answer[0] == "later" and answer[2] for answer in plain)
    assert any(answer[0] == "later" and not answer[2] for answer in plain)
