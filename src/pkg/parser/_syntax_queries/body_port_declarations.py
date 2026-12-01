"""Whether a port declaration in a module body names a port of that module.

A module with a non-ANSI port list (`module m(a, b);`) declares the direction and type of each port in its body
(`inout a;`). A body declaration for a name that is not in that list, or in a module whose ports are declared in
the header, is rejected by the language. The answer is read from the syntax alone."""
from __future__ import annotations

from ..traversal.preorder import preorder
from ..syntax_kinds import INOUT_KEYWORD_TOKEN_KIND, NON_ANSI_PORT_LIST_KIND, PORT_DECLARATION_KIND, PORT_REFERENCE_KIND
from .module_ports import _declarator_names
from .shared import raw_node_children


def is_inout_port_declaration_in_body(raw: object) -> bool:
    """True for a `PortDeclaration` whose direction is `inout`."""
    if getattr(raw, "kind", None) != PORT_DECLARATION_KIND:
        return False
    direction = getattr(getattr(raw, "header", None), "direction", None)
    return getattr(direction, "kind", None) == INOUT_KEYWORD_TOKEN_KIND


def _non_ansi_port_names(port_list: object) -> set[str]:
    names: set[str] = set()
    for found in preorder(port_list, raw_node_children):
        if getattr(found, "kind", None) == PORT_REFERENCE_KIND:
            text = getattr(getattr(found, "name", None), "valueText", "")
            if text:
                names.add(text)
    return names


def port_declaration_names_a_port(raw: object) -> bool:
    """True when every name the body declaration declares is in the module's non-ANSI port list. False when the
    module declares its ports in the header, has no port list, or the declaration names something that is not a
    port: the language rejects each of those."""
    module = getattr(raw, "parent", None)
    port_list = getattr(getattr(module, "header", None), "ports", None)
    if port_list is None or getattr(port_list, "kind", None) != NON_ANSI_PORT_LIST_KIND:
        return False
    declared = _declarator_names(raw)
    return bool(declared) and set(declared) <= _non_ansi_port_names(port_list)
