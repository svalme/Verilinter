"""The generate constructs above a node are climbed for once, whichever question asks.

The values of the enclosing loops and the answer to whether an enclosing branch is switched off both start from the same chain
(`analysis/generate/chain.py`). Asked for every node of a nest, the two questions together take exactly as many steps up the
tree as one of them does."""
from __future__ import annotations

from src.pkg.analysis.generate.arms import generate_arms_above
from src.pkg.analysis.generate.branches import in_inactive_generate_branch
from src.pkg.analysis.generate.loops import generate_bindings
from src.pkg.parser._syntax_queries.procedural.syntax_walks import node_syntax_children
from src.pkg.parser.parse import parse_text
from src.pkg.parser.traversal.preorder import preorder
from tests.support.designs import nested_generate_writes
from tests.support.pass_counting import count_calls

STEP_UP = "chain.py:step"  # the step of the climb that builds the chain of one node
DEPTH = 16


def _kind_tests(ask_both: bool, shared_cache: bool, arms: bool = False) -> int:
    tree = parse_text(nested_generate_writes(DEPTH))
    nodes = list(preorder(tree.root, lambda node: list(node_syntax_children(node))))
    cache: dict = {}
    second: dict = cache if shared_cache else {}

    def ask() -> None:
        for node in nodes:
            generate_bindings(node, None, cache)
            if ask_both:
                in_inactive_generate_branch(node, None, second)
            if arms:
                generate_arms_above(node, tree.sourceManager, second)

    return count_calls(ask, [STEP_UP])[STEP_UP]


def test_asking_both_questions_climbs_no_more_than_asking_one() -> None:
    one = _kind_tests(ask_both=False, shared_cache=True)
    both = _kind_tests(ask_both=True, shared_cache=True)

    assert one > 0
    assert both == one


def test_the_count_sees_a_second_climb() -> None:
    """The measure is able to tell: with a cache of its own for the second question (as each question had before) the nest is climbed twice."""
    one = _kind_tests(ask_both=False, shared_cache=True)
    apart = _kind_tests(ask_both=True, shared_cache=False)

    assert apart == 2 * one


def test_naming_the_arms_of_each_node_climbs_no_more_than_the_other_questions() -> None:
    """The arms kept with each instance are read from the chain the other questions already built."""
    both = _kind_tests(ask_both=True, shared_cache=True)
    with_arms = _kind_tests(ask_both=True, shared_cache=True, arms=True)

    assert with_arms == both
    assert _kind_tests(ask_both=False, shared_cache=True, arms=True) == both


def test_the_count_sees_the_arms_climbing_alone() -> None:
    """The measure is able to tell: with a cache of its own for the arms, the nest is climbed twice."""
    one = _kind_tests(ask_both=False, shared_cache=True)

    assert _kind_tests(ask_both=False, shared_cache=False, arms=True) == 2 * one
