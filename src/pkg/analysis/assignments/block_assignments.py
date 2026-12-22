"""The assignments under a statement, read from syntax alone and found once for every consumer that asks.

A procedural block, a module member and a case statement are each asked "which assignments are inside you, and what does each write?"
by more than one analysis (the mixed-style and repeated-write triggers of a block, the state machine search, the write summary of
every member of a module). Each used to walk the subtree itself and read the view of each assignment again, so a block was walked
once for each consumer. `BlockAssignments` holds the answer for one root: the views of its assignments in source order, the walk
stopping at a nested procedural block. It is built from syntax only (no scope), so it can be asked for a node the walk has not
reached, and it is kept in the module cache under the root, so the second consumer reads it."""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property

from ...caching.node_cache import MISSING, NodeCacheLike, node_cache_get, node_cache_put
from ...caching.tags import cache_tag
from ...parser.syntax import iter_assignment_nodes
from .assignment_records import AssignmentView, assignment_view

_TAG = cache_tag("block_assignments", __name__)


@dataclass(frozen=True)
class BlockAssignments:
    """The assignments under one root, in source order, each as the view of its syntax. An assignment with no left or right
    side has no view and is not listed."""

    views: tuple[AssignmentView, ...] = field(default=())

    @cached_property
    def written_names(self) -> frozenset[str]:
        """The names written by any assignment of the root."""
        return frozenset(name for view in self.views for name in view.target_names)


_EMPTY = BlockAssignments()


def block_assignments(root: object, cache: NodeCacheLike | None) -> BlockAssignments:
    """The assignments under `root`. With a cache the answer is made once for the root and read after that; with none it is made
    again for each call (a caller with no module cache, as in a test over a bare node)."""
    cached = node_cache_get(cache, _TAG, root)
    if cached is not MISSING:
        return cached  # type: ignore[return-value]
    views = tuple(view for view in map(assignment_view, iter_assignment_nodes(root)) if view is not None)
    found = BlockAssignments(views) if views else _EMPTY
    node_cache_put(cache, _TAG, root, found)
    return found
