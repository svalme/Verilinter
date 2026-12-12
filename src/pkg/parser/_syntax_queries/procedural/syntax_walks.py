"""Enumerating the syntax nodes under a node: the children of a node, and the identifiers under it.

Pure syntax: no scope, no analysis of what an identifier does."""
from __future__ import annotations

from collections.abc import Iterator

from ...types import SyntaxNode
from ..shared import identifier_name
from ..node_kind_checks import is_identifier_name_node
from ...traversal.preorder import preorder
from ...traversal.visited_once import VisitedOnce
from ...node_access import kind_of
from ...syntax_kinds import DOUBLE_COLON_TOKEN_KIND, SCOPED_NAME_KIND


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


def iter_name_nodes(root: SyntaxNode) -> Iterator[SyntaxNode]:
    """The names an expression reads: a plain name, or a name qualified with a scope (`pkg::NAME`) taken whole."""
    pending = [root]
    seen = VisitedOnce()
    while pending:
        node = pending.pop()
        if not seen.first_time(node):
            continue
        if kind_of(node) == SCOPED_NAME_KIND and kind_of(getattr(node, "separator", None)) == DOUBLE_COLON_TOKEN_KIND:
            yield node
        elif is_identifier_name_node(node) and identifier_name(node):
            yield node
        else:
            pending.extend(reversed(syntax_children(node)))
