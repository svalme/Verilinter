"""Recursion that costs heap memory and not call stack, so nesting depth never changes an answer.

A recursive query is written as a generator function. Where it would call itself, or another such query, it writes
`result = yield query.descend(arguments)` instead of `result = query(arguments)`. `run_descent` keeps the pending
calls on a list, so a design nested a thousand levels deep needs no more Python frames than one nested three.

A node that one query is already working on higher in the same descent (a structure that loops back, built by
hand) is answered with that query's default and recorded as a cycle, as `guarded_traversal` does. The default is a
value, or a function of the node when the answer depends on it.
"""
from __future__ import annotations

import functools
from collections.abc import Callable, Generator
from dataclasses import dataclass
from types import CodeType
from typing import Any, TypeVar, cast

from .traversal_guard import TruncationReason, _copy_default, _make_node_extractor, record_truncation

F = TypeVar("F", bound=Callable[..., Any])


@dataclass(frozen=True)
class Descend:
    """One call a query asks the driver to make: the generator to run, the node it works on and its default answer."""

    generator: Generator[Any, Any, Any]
    node: object
    default: Any


def _default_for(default: Any, node: object) -> Any:
    return default(node) if callable(default) else _copy_default(default)


def run_descent(generator: Generator[Any, Any, Any], node: object, default: Any = None) -> Any:
    """Run `generator` and every call it asks for to the end, and return the answer of `generator`."""
    frames: list[tuple[Generator[Any, Any, Any], tuple[int, CodeType]]] = []
    active: dict[tuple[int, CodeType], object] = {}  # (node, query) being worked on; the node is held so its address cannot be reused
    pending: Descend | None = Descend(generator, node, default)
    value: Any = None
    try:
        while True:
            if pending is not None:
                call, pending = pending, None
                key = (id(getattr(call.node, "raw", call.node)), call.generator.gi_code)
                if call.node is None:
                    call.generator.close()
                    value = _default_for(call.default, call.node)
                elif key in active:
                    record_truncation(
                        query_name=call.generator.gi_code.co_qualname,
                        node=call.node,
                        depth=len(frames),
                        limit=0,
                        reason=TruncationReason.CYCLE_DETECTED,
                    )
                    call.generator.close()
                    value = _default_for(call.default, call.node)
                else:
                    active[key] = call.node
                    frames.append((call.generator, key))
                    value = None
            if not frames:
                return value
            current, key = frames[-1]
            try:
                request = current.send(value)
            except StopIteration as stop:
                frames.pop()
                del active[key]
                value = stop.value
                continue
            pending = request
    finally:
        for open_generator, _key in frames:
            open_generator.close()


def iterative(node_arg: int | str = 0, default: Any = None) -> Callable[[F], F]:
    """Make a generator function a query: called like a function it returns its answer; `query.descend(...)` gives
    the call a generator asks the driver for. `node_arg` names the argument that is the node the query works on."""

    def decorator(function: F) -> F:
        extract_node = _make_node_extractor(function, node_arg)

        @functools.wraps(function)
        def query(*args: Any, **kwargs: Any) -> Any:
            return run_descent(function(*args, **kwargs), extract_node(args, kwargs), default)

        def descend(*args: Any, **kwargs: Any) -> Descend:
            return Descend(function(*args, **kwargs), extract_node(args, kwargs), default)

        query.descend = descend  # type: ignore[attr-defined]
        return cast(F, query)

    return decorator
