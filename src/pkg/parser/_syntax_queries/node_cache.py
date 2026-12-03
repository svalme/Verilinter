"""Container-scoped memoization keyed by syntax node identity.

pyslang hands out short-lived Python wrappers, so a bare ``id(node)`` key can
be reused by a different node once the first wrapper is collected, returning
another node's cached result. Entries therefore hold the node itself, which
keeps its ``id`` from being reused for the cache's lifetime, and a hit is
accepted only when the stored node is the queried node.

Each top-level design container (module, interface, program, or package) owns
a ``NodeCache`` instance. In streaming walks the walker closes a container's
cache on exit, releasing all entries and pinned wrappers immediately and
severing any accidental reference cycles.
"""

from __future__ import annotations

import functools
import inspect
from typing import Any, Callable, TypeAlias, TypeVar

MISSING: object = object()

F = TypeVar("F", bound=Callable[..., Any])


class NodeCache:
    """Container-scoped memoization table with an explicit lifecycle.

    Stores ``(node, value)`` pairs under ``(tag, id(node))`` so wrapper
    addresses cannot be recycled while cached. Calling ``clear()`` or
    ``close()`` drops all stored entries and pinned syntax wrappers
    immediately.
    """

    __slots__ = ("_entries", "_closed", "__weakref__")

    def __init__(self) -> None:
        self._entries: dict[tuple[str, int], tuple[object, object]] = {}
        self._closed: bool = False

    @property
    def closed(self) -> bool:
        return self._closed

    def __len__(self) -> int:
        return len(self._entries)

    def get(self, tag: str, node: object) -> object:
        """Return the value stored for ``node`` under ``tag``, else ``MISSING``."""
        if self._closed:
            return MISSING
        entry = self._entries.get((tag, id(node)))
        if entry is not None and entry[0] is node:
            return entry[1]
        return MISSING

    def put(self, tag: str, node: object, value: object) -> None:
        """Store ``value`` for ``node`` under ``tag``.

        Raises ``RuntimeError`` if called after ``close()``.
        """
        if self._closed:
            raise RuntimeError("Cannot write to a closed NodeCache")
        self._entries[(tag, id(node))] = (node, value)

    def clear(self) -> None:
        """Drop all cached entries and pinned node references."""
        self._entries.clear()

    def close(self) -> None:
        """Clear all entries and mark the cache closed against further writes."""
        self._entries.clear()
        self._closed = True


NodeCacheLike: TypeAlias = NodeCache | dict[object, object]


def node_cache_get(cache: NodeCacheLike | None, tag: str, node: object) -> object:
    """Return the value stored for ``node`` under ``tag``, else ``MISSING``."""
    if cache is None:
        return MISSING
    if isinstance(cache, NodeCache):
        return cache.get(tag, node)
    entry = cache.get((tag, id(node)))
    if isinstance(entry, tuple) and len(entry) == 2 and entry[0] is node:
        return entry[1]
    return MISSING


def node_cache_put(cache: NodeCacheLike | None, tag: str, node: object, value: object) -> None:
    if cache is None:
        return
    if isinstance(cache, NodeCache):
        cache.put(tag, node, value)
    else:
        cache[(tag, id(node))] = (node, value)


def extract_module_cache(obj: object) -> NodeCacheLike | None:
    """Extract a container node cache from a NodeCache, dict, Context, or frame object."""
    if isinstance(obj, (NodeCache, dict)):
        return obj
    node_cache = getattr(obj, "node_cache", None)
    if isinstance(node_cache, (NodeCache, dict)):
        return node_cache
    module_frame = getattr(obj, "module_frame", None)
    if module_frame is not None and isinstance(module_frame.cache, (NodeCache, dict)):
        return module_frame.cache
    data = getattr(obj, "data", None)
    if isinstance(data, dict):
        cache = data.get("module_cache")
        if isinstance(cache, (NodeCache, dict)):
            return cache
    return None


def memoized_node_query(
    tag: str,
    node_arg: int | str = 0,
    ctx_arg: int | str | None = None,
) -> Callable[[F], F]:
    """Decorator memoizing AST syntax queries per module cache.

    Guarantees immunity against PyBind11 object address recycling by binding
    the cached node instance to the lifetime of the cache entry.

    Extracts the syntax node (unwrapping `raw` if a VNode adapter is provided)
    and resolves the cache dictionary from the invocation arguments.
    """
    def decorator(func: F) -> F:
        param_names: list[str] = []
        try:
            sig = inspect.signature(func)
            param_names = list(sig.parameters.keys())
        except (ValueError, TypeError):
            pass

        def _get_node(args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
            val = None
            if isinstance(node_arg, str):
                if node_arg in kwargs:
                    val = kwargs[node_arg]
                elif node_arg in param_names:
                    idx = param_names.index(node_arg)
                    if idx < len(args):
                        val = args[idx]
            elif isinstance(node_arg, int):
                if node_arg < len(args):
                    val = args[node_arg]
                elif param_names and node_arg < len(param_names) and param_names[node_arg] in kwargs:
                    val = kwargs[param_names[node_arg]]
            if val is not None:
                return getattr(val, "raw", val)
            return None

        def _get_cache(args: tuple[Any, ...], kwargs: dict[str, Any]) -> NodeCacheLike | None:
            if ctx_arg is not None:
                val = None
                if isinstance(ctx_arg, str):
                    if ctx_arg in kwargs:
                        val = kwargs[ctx_arg]
                    elif ctx_arg in param_names:
                        idx = param_names.index(ctx_arg)
                        if idx < len(args):
                            val = args[idx]
                elif isinstance(ctx_arg, int):
                    if ctx_arg < len(args):
                        val = args[ctx_arg]
                    elif param_names and ctx_arg < len(param_names) and param_names[ctx_arg] in kwargs:
                        val = kwargs[param_names[ctx_arg]]
                if val is not None:
                    return extract_module_cache(val)
            for kw in ("cache", "ctx", "context"):
                if kw in kwargs:
                    c = extract_module_cache(kwargs[kw])
                    if c is not None:
                        return c
            for arg in args:
                c = extract_module_cache(arg)
                if c is not None:
                    return c
            return None

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            node = _get_node(args, kwargs)
            if node is None:
                return func(*args, **kwargs)

            cache = _get_cache(args, kwargs)
            if cache is None:
                return func(*args, **kwargs)

            cached = node_cache_get(cache, tag, node)
            if cached is not MISSING:
                return cached

            res = func(*args, **kwargs)
            node_cache_put(cache, tag, node, res)
            return res

        return wrapper  # type: ignore[return-value]

    return decorator

