"""`_as_tuples` replaces every list inside a value by a tuple, at any depth, with no recursion and no help from the parser package:
the same result as a recursive version on ordinary nesting, an answer for nesting deeper than the call stack, and a stop at a
sequence that holds itself."""
from __future__ import annotations

import sys
from typing import Any

import pytest

from src.pkg.semantic.models.instance_record import _as_tuples


def _recursive(item: Any) -> Any:
    if not isinstance(item, (list, tuple)):
        return item
    return tuple(_recursive(part) for part in item)


@pytest.mark.parametrize(
    "value",
    [
        7,
        "text",
        None,
        [],
        (),
        [1, 2, 3],
        [1, [2, [3, (4, [5])]], "x"],
        [("a", 1, [None]), [("b", 2, [])], ()],
        [[], [[]], [[[]]]],
    ],
)
def test_the_result_is_what_a_recursive_version_gives(value: Any) -> None:
    assert _as_tuples(value) == _recursive(value)


def test_nothing_that_is_not_a_sequence_is_changed() -> None:
    marker = object()

    assert _as_tuples(marker) is marker


def test_no_list_is_left_at_any_depth() -> None:
    result = _as_tuples([[1, [2]], (3, [4, [5]])])

    def lists_inside(item: Any) -> int:
        return 0 if not isinstance(item, (list, tuple)) else (isinstance(item, list)) + sum(lists_inside(p) for p in item)

    assert lists_inside(result) == 0


def test_nesting_deeper_than_the_call_stack_is_answered() -> None:
    depth = sys.getrecursionlimit() + 500
    deep: list = []
    current = deep
    for _ in range(depth):
        inner: list = []
        current.append(inner)
        current = inner

    result = _as_tuples(deep)

    counted = 0
    while result:
        result = result[0]
        counted += 1
    assert counted == depth


def test_a_sequence_that_holds_itself_is_cut_where_it_repeats() -> None:
    looped: list = [1]
    looped.append(looped)

    assert _as_tuples(looped) == (1, ())


def test_the_same_list_twice_side_by_side_is_not_a_cycle() -> None:
    shared = [1, 2]

    assert _as_tuples([shared, shared]) == ((1, 2), (1, 2))
