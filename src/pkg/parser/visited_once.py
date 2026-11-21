"""A record of the nodes a walk has met, so a chain that loops back ends at the first repeat."""
from __future__ import annotations


class VisitedOnce:
    """`first_time(node)` is True once per node. The record holds the node itself, so its address cannot be
    reused by another object while the record lives."""

    def __init__(self) -> None:
        self._nodes: dict[int, object] = {}

    def first_time(self, node: object) -> bool:
        key = id(node)
        if key in self._nodes:
            return False
        self._nodes[key] = node
        return True
