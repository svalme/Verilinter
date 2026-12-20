"""Facts about what a syntax node sits inside, answered from the syntax tree alone.

Each question takes the node and, optionally, the module cache (or a context that holds one). With a cache every node keeps
its answer, so the uses under a deep nest read the answer of the node above instead of climbing to the root again."""
from __future__ import annotations

from ...caching.tags import cache_tag
from ..node_access import kind_of
from ..syntax_kinds import FOR_LOOP_STATEMENT_KIND, MODULE_DECLARATION_KIND
from .node_chain import chain_value
from .node_kind_checks import is_procedural_block

_PROCEDURAL_BLOCK_ABOVE_TAG = cache_tag("procedural_block_above", __name__)
_MODULE_ABOVE_TAG = cache_tag("module_above", __name__)
_FOR_LOOP_HEADER_TAG = cache_tag("in_for_loop_header", __name__)


def syntax_enclosing_procedural_block(raw: object, cache: object | None = None) -> object | None:
    """The nearest procedural block above `raw`, or None. With `cache` each node keeps its answer, so a use under a
    deep nest does not climb to the root again."""

    def step(_child: object, above: object, block: object | None) -> object | None:
        return above if is_procedural_block(above) else block

    return chain_value(raw, cache, _PROCEDURAL_BLOCK_ABOVE_TAG, lambda _last: None, step)


def syntax_enclosing_module(raw: object, cache: object | None = None) -> object | None:
    """The nearest module declaration above `raw`, or None. With `cache` each node keeps its answer, so the blocks of
    one module share the climb."""

    def step(_child: object, above: object, module: object | None) -> object | None:
        return above if kind_of(above) == MODULE_DECLARATION_KIND else module

    return chain_value(raw, cache, _MODULE_ABOVE_TAG, lambda _last: None, step)


def syntax_in_for_loop_header(raw: object, cache: object | None = None) -> bool:
    """True if `raw` sits in the init/stop/iteration clauses of its nearest enclosing `for` loop, not in the loop's
    body statement. The side is told by which child of the loop the node hangs from. With `cache` (the module cache,
    or a context that holds one) each node keeps its answer, so the assignments of a deep nest share the climb."""

    def step(child: object, above: object, in_header: bool) -> bool:
        if kind_of(above) == FOR_LOOP_STATEMENT_KIND:
            return child is not getattr(above, "statement", None)
        return in_header

    return chain_value(raw, cache, _FOR_LOOP_HEADER_TAG, lambda _last: False, step)
