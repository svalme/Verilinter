"""How the work of the inactive-branch question grows with the depth of the generate nest around a node.

A node under `n` nested `if` generate blocks sits below `n` conditions. Asked for each of `n` writes with its own climb, the
question evaluates `n * (n + 1) / 2` conditions. Each condition is evaluated for the scope of the question once, whatever
the number of nodes below it, so the count of evaluations over the writes must grow by a fixed step per level: the step from
16 levels to 32 is twice the step from 8 to 16."""
from __future__ import annotations

import pytest

from src.pkg.parser._syntax_queries.generate.blocks import in_inactive_generate_branch
from src.pkg.parser._syntax_queries.procedural.syntax_walks import node_syntax_children
from src.pkg.parser.parse import parse_text
from src.pkg.parser.traversal.preorder import preorder
from tests.support.designs import nested_generate_writes
from tests.support.pass_counting import count_calls

CONDITION_EVALUATION = "constant_evaluation.py:evaluate_constant_expression"


def _evaluations(depth: int) -> int:
    tree = parse_text(nested_generate_writes(depth))
    nodes = list(preorder(tree.root, lambda node: list(node_syntax_children(node))))
    cache: dict = {}

    def ask_for_every_node() -> None:
        for node in nodes:
            in_inactive_generate_branch(node, None, cache)

    return count_calls(ask_for_every_node, [CONDITION_EVALUATION])[CONDITION_EVALUATION]


@pytest.fixture(scope="module")
def evaluations_by_depth() -> dict[int, int]:
    return {depth: _evaluations(depth) for depth in (8, 16, 32)}


def test_the_conditions_evaluated_grow_by_a_fixed_step_per_level(evaluations_by_depth) -> None:
    eight, sixteen, thirty_two = (evaluations_by_depth[depth] for depth in (8, 16, 32))

    assert thirty_two - sixteen == 2 * (sixteen - eight), (eight, sixteen, thirty_two)
