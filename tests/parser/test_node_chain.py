"""`chain_value`: a value built from the value of the node above, taken once per node for the whole descent."""
from __future__ import annotations

from types import SimpleNamespace

from src.pkg.parser._syntax_queries.node_chain import chain_value
from tests.support.termination import terminates_within


def _line(depth: int) -> list[SimpleNamespace]:
    """`depth + 1` nodes, the first the root, each the parent of the next."""
    nodes = [SimpleNamespace(parent=None, name=0)]
    for index in range(1, depth + 1):
        nodes.append(SimpleNamespace(parent=nodes[-1], name=index))
    return nodes


def _depth(node: SimpleNamespace, cache: dict | None, calls: list | None = None) -> int:
    def step(child, above, value):
        if calls is not None:
            calls.append(child.name)
        return value + 1

    return chain_value(node, cache, "depth", lambda _last: 0, step)


def test_the_value_of_a_node_is_a_step_from_the_value_of_the_node_above() -> None:
    nodes = _line(5)

    assert [_depth(node, None) for node in nodes] == [0, 1, 2, 3, 4, 5]


def test_the_value_is_the_same_with_and_without_the_cache() -> None:
    nodes = _line(30)
    cache: dict = {}

    assert [_depth(node, cache) for node in reversed(nodes)] == [_depth(node, None) for node in reversed(nodes)]


def test_each_node_takes_its_step_once_for_the_whole_descent() -> None:
    nodes = _line(40)
    cache: dict = {}
    calls: list = []

    for node in nodes:  # the deepest node last: each ask finds its parent's value
        _depth(node, cache, calls)
    _depth(nodes[-1], cache, calls)  # asking again takes no step

    assert calls == list(range(1, 41))


def test_a_value_that_is_not_changed_by_a_step_is_shared_by_the_nodes_it_passes() -> None:
    nodes = _line(6)
    marker = ("a tuple",)

    def step(child, above, value):
        return value

    values = [chain_value(node, {}, "same", lambda _last: marker, step) for node in nodes]

    assert all(value is marker for value in values)


def test_the_walk_can_go_by_another_link_than_the_parent_and_the_base_sees_where_it_ended() -> None:
    # a chain of links where each node names the one before it as `previous`
    first = SimpleNamespace(previous=None, name="first")
    second = SimpleNamespace(previous=first, name="second")
    third = SimpleNamespace(previous=second, name="third")

    result = chain_value(
        third,
        {},
        "position",
        lambda last: (last.name, 1),
        lambda node, above, value: (value[0], value[1] + 1),
        up=lambda node: node.previous,
    )

    assert result == ("first", 3)


def test_a_cycle_of_parents_ends_the_walk() -> None:
    a = SimpleNamespace(parent=None, name="a")
    b = SimpleNamespace(parent=a, name="b")
    a.parent = b

    with terminates_within(budget_s=2):
        value = chain_value(a, {}, "cycle", lambda _last: 0, lambda child, above, value: value + 1)

    assert value == 2  # each node of the cycle takes its step once, then the walk ends
