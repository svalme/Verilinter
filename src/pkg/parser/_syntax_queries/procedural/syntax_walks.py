"""Enumerating the syntax nodes under a node: the children of a node, and the identifiers under it.

Pure syntax: no scope, no analysis of what an identifier does."""
from __future__ import annotations

from collections.abc import Iterator

from ...types import SyntaxNode
from ..shared import identifier_name
from ..node_kind_checks import is_identifier_name_node
from ...traversal.preorder import preorder


def node_syntax_children(node: object) -> Iterator[SyntaxNode]:
    try:
        children = iter(node)
    except TypeError:
        return
    for child in children:
        if isinstance(child, SyntaxNode):
            yield child


def syntax_children(node: object) -> list[SyntaxNode]:
    return [child for child in node_syntax_children(node) if isinstance(child, SyntaxNode)]


def iter_identifier_nodes(root: SyntaxNode) -> Iterator[tuple[str, SyntaxNode]]:
    if not isinstance(root, SyntaxNode):
        return

    for node in preorder(root, syntax_children):
        if is_identifier_name_node(node):
            name = identifier_name(node)
            if name:
                yield name, node
