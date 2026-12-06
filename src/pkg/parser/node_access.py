"""Typed structural boundary for reading common attributes from raw syntax nodes and tokens."""
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class SyntaxNodeLike(Protocol):
    """Minimal structural protocol shared by `pyslang` syntax nodes, tokens, and test mocks."""

    @property
    def kind(self) -> Any: ...


def kind_of(node: object) -> Any:
    """Return `node.kind` when present, or `None` for untyped or `None` values."""
    return getattr(node, "kind", None)
