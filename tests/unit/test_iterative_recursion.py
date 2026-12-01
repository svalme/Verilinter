"""The driver behind recursive queries: depth costs heap memory and no depth changes an answer."""
from __future__ import annotations

import sys

import pytest

from src.pkg.parser.traversal.iterative_recursion import iterative


class Node:
    def __init__(self, child: "Node | None" = None) -> None:
        self.child = child


@iterative(default=-1)
def height(node: Node):
    if node.child is None:
        return 1
    below = yield height.descend(node.child)
    return below + 1


def _chain(length: int) -> Node:
    node = Node()
    for _ in range(length - 1):
        node = Node(node)
    return node


def test_chain_far_deeper_than_the_python_recursion_limit_gets_its_answer() -> None:
    length = sys.getrecursionlimit() * 20

    assert height(_chain(length)) == length


def test_node_that_is_its_own_child_ends_with_the_default_of_the_repeated_call() -> None:
    node = Node()
    node.child = node

    assert height(node) == 0  # the repeated call answers -1, and the call above it adds 1


def test_missing_node_answers_the_default() -> None:
    assert height(None) == -1


def test_exception_in_a_nested_call_reaches_the_caller() -> None:
    @iterative()
    def fail(node: Node):
        if node.child is None:
            raise ValueError("leaf")
        yield fail.descend(node.child)

    with pytest.raises(ValueError):
        fail(_chain(50))
