"""The call a node sits in: its nearest argument and its nearest invocation, found once for the whole climb.

Three questions about an identifier ask what call it is part of: whether it is passed to a user subroutine, whether it is
the output argument of a system task and whether it is inside a type-query system function. Each used to climb from the
identifier to the root, so an identifier far below the root paid its depth three times, in a design with no call at all.
The two facts they need are the nearest argument and the nearest invocation above a node; each is a step from the same
fact about the node above, so `chain_value` keeps them per node and a climb ends at the first ancestor already known."""
from __future__ import annotations

from ..syntax_kinds import INVOCATION_EXPRESSION_KIND, NAMED_ARGUMENT_KIND, ORDERED_ARGUMENT_KIND
from .node_chain import chain_value
from ...caching.tags import cache_tag
from ..node_access import kind_of

_CALL_CONTEXT_TAG = cache_tag("call_context", __name__)
_ARGUMENT_KINDS = (ORDERED_ARGUMENT_KIND, NAMED_ARGUMENT_KIND)
_NO_CALL: tuple[object | None, object | None] = (None, None)


def _step(
    _child: object, above: object, known: tuple[object | None, object | None]
) -> tuple[object | None, object | None]:
    kind = kind_of(above)
    if kind in _ARGUMENT_KINDS:
        return (above, known[1])
    if kind == INVOCATION_EXPRESSION_KIND:
        return (known[0], above)
    return known


def call_context(raw: object, cache: object | None = None) -> tuple[object | None, object | None]:
    """`(nearest argument, nearest invocation)` strictly above `raw`, each None when there is none.

    The argument is an ordered or named argument; the invocation is a call expression. `cache` is the module cache or a
    context that holds one, or None for no memo."""
    return chain_value(raw, cache, _CALL_CONTEXT_TAG, lambda _last: _NO_CALL, _step)
