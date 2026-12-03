"""A fact about a node that is its own step up in front of the same fact about the node above it, kept per node.

A use that asks what encloses it by walking up from itself pays its depth, and in a long if / else-if chain that is
quadratic over the chain. The branch signature of a node, its place in an else-if chain and the generate constructs above
it are all of that kind: the value of a node is a step taken from the value of the node above. `chain_value` takes the
steps once for the whole descent: with a cache each node on the way up keeps its value, and a node reads the value of the
first ancestor already known."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from ..traversal.visited_once import VisitedOnce
from ...caching.node_cache import MISSING, extract_module_cache, node_cache_get, node_cache_put

V = TypeVar("V")


def parent_of(node: object) -> object | None:
    return getattr(node, "parent", None)


def chain_value(
    raw: object,
    cache: object | None,
    tag: str,
    base_of: Callable[[object], V],
    step: Callable[[object, object, V], V],
    up: Callable[[object], object | None] = parent_of,
) -> V:
    """The value of `raw`, where the value of a node is `step(node, above, value_of_above)` and the walk up goes by
    `up` (the parent by default) until it ends.

    `base_of(last)` is the value at the end of the walk, where `last` is the node it ended on (the root, or a node
    where a repeat ended the walk). `step` is called once for each node that has no value yet, from the one nearest the
    end of the walk down to `raw`; it may return the value it was given, which then is shared. `cache` is the module cache
    or a context that holds one, or None for no memo, and `tag` names the question in it."""
    cache = extract_module_cache(cache) if cache is not None else None
    steps: list[tuple[object, object]] = []
    node = raw
    above = up(node)
    seen = VisitedOnce()
    known: Any = MISSING
    while above is not None and seen.first_time(above):
        hit = node_cache_get(cache, tag, node)
        if hit is not MISSING:
            known = hit
            break
        steps.append((node, above))
        node = above
        above = up(node)
    value = base_of(node) if known is MISSING else known
    for child, parent in reversed(steps):
        value = step(child, parent, value)
        node_cache_put(cache, tag, child, value)
    return value
