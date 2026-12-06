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


@iterative(default=-1)
def height_first(node: Node | None = None):
    if node.child is None:
        return 1
    below = yield height_first.descend(node.child)
    return below + 1


@iterative(node_arg=1, default=-1)
def height_second(scope: object, node: Node):
    if node.child is None:
        return 1
    below = yield height_second.descend(scope, node.child)
    return below + 1


@iterative(node_arg="expr", default=-1)
def height_named(scope: object, expr: Node):
    if expr.child is None:
        return 1
    below = yield height_named.descend(scope, expr=expr.child)
    return below + 1


def test_node_given_by_keyword_at_the_default_position_is_the_node_of_the_query() -> None:
    assert height_first(node=_chain(30)) == 30


def test_node_given_by_position_is_still_the_node_of_the_query() -> None:
    assert height_first(_chain(30)) == 30


def test_node_left_out_at_the_default_position_answers_the_default() -> None:
    assert height_first() == -1


def test_node_given_by_keyword_at_another_position_is_the_node_of_the_query() -> None:
    assert height_second(None, node=_chain(30)) == 30
    assert height_second(None, _chain(30)) == 30


def test_node_named_by_the_decorator_is_found_by_keyword_and_by_position() -> None:
    assert height_named(None, expr=_chain(30)) == 30
    assert height_named(None, _chain(30)) == 30
