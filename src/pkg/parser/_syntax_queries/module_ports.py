"""The ports of each module in a parsed file, read from the syntax alone."""
from __future__ import annotations

from typing import Iterator

from ..syntax_kinds import (
    BIND_DIRECTIVE_KIND,
    CASE_GENERATE_KIND,
    CASE_ITEM_KINDS,
    CHECKER_DECLARATION_KIND,
    COMPILATION_UNIT_KIND,
    ELSE_CLAUSE_KIND,
    GENERATE_BLOCK_KIND,
    GENERATE_REGION_KIND,
    HIERARCHY_INSTANTIATION_KIND,
    IF_GENERATE_KIND,
    INTERFACE_DECLARATION_KIND,
    INTERFACE_PORT_HEADER_KIND,
    LOOP_GENERATE_KIND,
    MODULE_DECLARATION_KIND,
    PORT_DECLARATION_KIND,
    PROGRAM_DECLARATION_KIND,
)
from ..traversal.preorder import preorder
from ..types import SyntaxTree
from .declarators import _ansi_port_list_items, _explicit_port_direction, _inherited_port_direction
from .module_file import module_declaration_name
from .instantiation import instantiation_type_name
from .shared import identifier_name
from ..node_access import kind_of

_INSTANTIATION_MEMBER_CONTAINER_KINDS = frozenset(
    kind
    for kind in (
        COMPILATION_UNIT_KIND,
        MODULE_DECLARATION_KIND,
        INTERFACE_DECLARATION_KIND,
        PROGRAM_DECLARATION_KIND,
        CHECKER_DECLARATION_KIND,
        GENERATE_REGION_KIND,
        GENERATE_BLOCK_KIND,
    )
    if kind is not None
)

def _declarator_names(raw: object) -> list[str]:
    """The names declared by a port node: one per declarator."""
    names: list[str] = []
    declarators = getattr(raw, "declarators", None)
    if declarators is None:
        declarator = getattr(raw, "declarator", None)
        declarators = [declarator] if declarator is not None else []
    for declarator in declarators:
        name = identifier_name(getattr(declarator, "name", None)) or getattr(getattr(declarator, "name", None), "value", None)
        if isinstance(name, str) and name:
            names.append(name)
    return names


def module_port_directions(module: object) -> list[tuple[str, str | None]]:
    """`(name, direction)` of each port of a module declaration, in declaration order. The direction is None
    for a port with no direction keyword (an interface port)."""
    ports: list[tuple[str, str | None]] = []
    header_ports = getattr(getattr(module, "header", None), "ports", None)
    cache: dict = {}  # holds what each port inherits for the one pass over the list
    for item in _ansi_port_list_items(header_ports, cache):
        if kind_of(getattr(item, "header", None)) == INTERFACE_PORT_HEADER_KIND:
            direction = None
        else:
            direction = _explicit_port_direction(item) or _inherited_port_direction(item, cache)
        ports.extend((name, direction) for name in _declarator_names(item))
    if ports:
        return ports
    for member in getattr(module, "members", None) or ():
        if kind_of(member) == PORT_DECLARATION_KIND:
            direction = _explicit_port_direction(member)
            ports.extend((name, direction) for name in _declarator_names(member))
    return ports


def module_ports_in_file(tree: SyntaxTree) -> dict[str, list[tuple[str, str | None]]]:
    """Module name to its ports for each module declared at the top level of the file."""
    root = tree.root
    found: dict[str, list[tuple[str, str | None]]] = {}
    if kind_of(root) != COMPILATION_UNIT_KIND:
        return found
    for member in getattr(root, "members", None) or ():
        if kind_of(member) != MODULE_DECLARATION_KIND:
            continue
        name = module_declaration_name(member)
        if name:
            found.setdefault(name, module_port_directions(member))
    return found


def _instantiation_container_children(node: object) -> list[object]:
    """Structural children of `node` that can legally hold a `HierarchyInstantiation`.

    Skips procedural blocks, functions/tasks, declarations, port lists and expressions so the pre-scan only visits
    module/interface/program/checker member lists, generate constructs and `bind` directives."""
    kind = kind_of(node)
    if kind in _INSTANTIATION_MEMBER_CONTAINER_KINDS:
        return [member for member in (getattr(node, "members", None) or ()) if member is not None]
    if kind == LOOP_GENERATE_KIND:
        block = getattr(node, "block", None)
        return [block] if block is not None else []
    if kind == IF_GENERATE_KIND:
        children: list[object] = []
        block = getattr(node, "block", None)
        if block is not None:
            children.append(block)
        else_clause = getattr(node, "elseClause", None)
        if else_clause is not None:
            children.append(else_clause)
        return children
    if kind == ELSE_CLAUSE_KIND or kind in CASE_ITEM_KINDS:
        clause = getattr(node, "clause", None)
        return [clause] if clause is not None else []
    if kind == CASE_GENERATE_KIND:
        return [item for item in (getattr(node, "items", None) or ()) if item is not None]
    if kind == BIND_DIRECTIVE_KIND:
        instantiation = getattr(node, "instantiation", None)
        return [instantiation] if instantiation is not None else []
    return []


def _iter_instantiations(node: object) -> Iterator[object]:
    for found in preorder(node, _instantiation_container_children):
        if kind_of(found) == HIERARCHY_INSTANTIATION_KIND:
            yield found


def instantiated_module_names(tree: SyntaxTree) -> list[str]:
    """The sorted names of the modules a file instantiates, read from the syntax alone."""
    names = {instantiation_type_name(node) for node in _iter_instantiations(tree.root)}
    return sorted(name for name in names if name)
