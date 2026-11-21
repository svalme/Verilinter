"""A walk down a tree that costs heap memory and not call stack, so nesting depth never changes its answer."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator

from .visited_once import VisitedOnce


def preorder(root: object, children: Callable[[object], Iterable[object]]) -> Iterator[object]:
    """`root` and everything below it, parents before children and children in source order.

    `children(node)` names what to descend into, so it is also where a walk is told not to enter a subtree. A node
    reached twice (a structure that loops back, built by hand) is yielded the first time only.
    """
    pending = [root]
    seen = VisitedOnce()
    while pending:
        node = pending.pop()
        if not seen.first_time(node):
            continue
        yield node
        pending.extend(reversed(list(children(node))))
