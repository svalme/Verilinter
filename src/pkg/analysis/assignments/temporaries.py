"""Block-local temporaries: variables a combinational block uses as scratch space.

A variable that nothing outside its always block reads or writes, and that each read inside the block follows
an unconditional write to, never carries a value from one evaluation to the next, so it infers no latch.
"""
from __future__ import annotations

from ...caching.node_cache import MISSING, NodeCacheLike, extract_module_cache, node_cache_get, node_cache_put
from ...caching.tags import cache_tag
from ...parser.syntax import (
    chain_value,
    expression_statement_expression,
    is_block_statement,
    is_case_statement,
    is_conditional_statement,
    is_module_declaration_node,
    is_procedural_block,
    iter_identifier_nodes,
    iter_statement_nodes,
    module_port_directions,
    parent_of,
    syntax_enclosing_procedural_block,
    syntax_identifier_access_modes,
)
from ...parser.traversal.visited_once import VisitedOnce
from ...parser.types import SyntaxNode
from .assignment_records import assignment_target_names

_MODULE_IDENTIFIERS_TAG = cache_tag("module_identifier_index", __name__)
_UNCONDITIONAL_TARGETS_TAG = cache_tag("unconditional_assignment_targets", __name__)
_WRITTEN_BEFORE_TAG = cache_tag("written_before_in_enclosing_lists", __name__)


def unconditional_assignment_targets(statement: SyntaxNode) -> set[str]:
    """The names a statement assigns on every path through it, looking into plain begin-end blocks but not
    into conditionals or case statements."""
    names: set[str] = set()
    pending = [statement]
    seen = VisitedOnce()
    while pending:
        current = pending.pop()
        if not seen.first_time(current):
            continue
        if is_block_statement(current):
            pending.extend(
                child for child in iter_statement_nodes(current) if not (is_conditional_statement(child) or is_case_statement(child))
            )
            continue
        expr = expression_statement_expression(current)
        if expr is not None:
            names.update(assignment_target_names(expr))
    return names


def _is_inside(node: SyntaxNode, container: SyntaxNode, cache: NodeCacheLike | None = None) -> bool:
    if is_procedural_block(container):
        # procedural blocks do not nest, so the node is inside exactly when its nearest block is the container
        return syntax_enclosing_procedural_block(node, cache) is container
    current: object | None = node
    seen = VisitedOnce()
    while current is not None and seen.first_time(current):
        if current is container:
            return True
        current = getattr(current, "parent", None)
    return False


def _enclosing_module(node: SyntaxNode) -> SyntaxNode | None:
    current: object | None = node
    seen = VisitedOnce()
    while current is not None and seen.first_time(current):
        if is_module_declaration_node(current):
            return current  # type: ignore[return-value]
        current = getattr(current, "parent", None)
    return None


def _unconditional_targets(statement: SyntaxNode, cache: NodeCacheLike | None) -> frozenset[str]:
    cached = node_cache_get(cache, _UNCONDITIONAL_TARGETS_TAG, statement)
    if cached is not MISSING:
        return cached  # type: ignore[return-value]
    result = frozenset(unconditional_assignment_targets(statement))
    node_cache_put(cache, _UNCONDITIONAL_TARGETS_TAG, statement, result)
    return result


def _module_identifier_index(
    module: SyntaxNode, cache: NodeCacheLike
) -> tuple[frozenset[str], dict[str, tuple[SyntaxNode, ...]]]:
    """`(port_names, {name: occurrences})` for `module`, indexed once per module in `cache`."""
    cached = node_cache_get(cache, _MODULE_IDENTIFIERS_TAG, module)
    if cached is not MISSING:
        return cached  # type: ignore[return-value]
    port_names = frozenset(port_name for port_name, _direction in module_port_directions(module))
    grouped: dict[str, list[SyntaxNode]] = {}
    for occurrence_name, occurrence in iter_identifier_nodes(module):
        grouped.setdefault(occurrence_name, []).append(occurrence)
    index = (port_names, {occ_name: tuple(nodes) for occ_name, nodes in grouped.items()})
    node_cache_put(cache, _MODULE_IDENTIFIERS_TAG, module, index)
    return index


def _written_before_in_enclosing_lists(
    read: SyntaxNode, name: str, block: SyntaxNode, cache: NodeCacheLike | None = None
) -> bool:
    """True when a statement ahead of `read`, in the statement list that holds it or in one that encloses
    that, assigns `name` on every path."""

    def up(node: object) -> object | None:
        above = parent_of(node)
        return None if above is block else above

    def step(child: object, above: object, written: bool) -> bool:
        if written or not is_block_statement(above):
            return written
        for statement in iter_statement_nodes(above):
            if statement is child:
                return False
            if name in _unconditional_targets(statement, cache):
                return True
        return False

    # the answer for a node is the answer for the node above it, or a statement ahead of it in the list that holds it,
    # so with a cache each node keeps its answer for this name and the reads of one name share the climb
    return chain_value(read, cache, f"{_WRITTEN_BEFORE_TAG}:{name}", lambda _last: False, step, up)


def is_block_local_temporary(block: SyntaxNode, name: str, cache: object | None = None) -> bool:
    """True when `name` is read and written only inside `block`, and every read inside it follows an
    unconditional write on the same path. A port is never a temporary: it is observed outside the module.

    `cache` is the module cache or a context that holds one; when provided, the module's ports and identifier
    occurrences are indexed once per module instead of rescanning the module for every candidate variable."""
    module = _enclosing_module(block)
    if module is None:
        return False
    module_cache = extract_module_cache(cache)
    if module_cache is not None:
        port_names, occurrences_by_name = _module_identifier_index(module, module_cache)
        if name in port_names:
            return False
        occurrences: object = occurrences_by_name.get(name, ())
    else:
        if any(port_name == name for port_name, _direction in module_port_directions(module)):
            return False
        occurrences = (
            occurrence for occurrence_name, occurrence in iter_identifier_nodes(module) if occurrence_name == name
        )
    for occurrence in occurrences:  # type: ignore[attr-defined]
        reads, writes = syntax_identifier_access_modes(occurrence, module_cache)
        if not _is_inside(occurrence, block, module_cache):
            if reads or writes:
                return False
            continue
        if reads and not _written_before_in_enclosing_lists(occurrence, name, block, module_cache):
            return False
    return True
