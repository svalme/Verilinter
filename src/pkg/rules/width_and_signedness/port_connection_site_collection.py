"""Builds the sites of the port connections of one instantiation from the walk."""
from __future__ import annotations

from ...analysis.expressions.width_shapes.builder import build_shape_with_capacity, leaf_for_range
from ...analysis.port_connections.port_connection_sites import PortConnectionSite
from ...parser.syntax import (
    has_explicit_signedness_cast,
    hierarchical_instance_list,
    is_sign_neutral_expression,
    hierarchical_instance_name,
    hierarchical_instance_name_range,
    instantiation_type_name,
    named_port_connection_has_parentheses,
    named_port_connection_name,
    named_port_connection_name_range,
    port_connection_expression,
    port_connection_list,
    port_connection_style,
    source_text_for_node,
)
from ...source_keys.keys import ModuleKey, node_position
from ...vocabulary.symbols.binding_style import BindingStyle


def port_connection_sites(vnode: object, manager: object, module: ModuleKey | None) -> list[PortConnectionSite]:
    """The sites of the connections of every instance of the instantiation `vnode`, in the order they are written.

    An explicit, shorthand or positional connection has a site of its own. An instance with `.*` has one more, at the
    instance, that lists the ports written by name. A connection with no expression is skipped (it counts in the position
    of an ordered port, and its name counts among the ports a wildcard does not supply)."""
    sites: list[PortConnectionSite] = []
    child_name = instantiation_type_name(vnode.raw)
    for item in hierarchical_instance_list(vnode.raw):
        name = hierarchical_instance_name(item)
        name_range = hierarchical_instance_name_range(item)
        instance = None if name is None or name_range is None else leaf_for_range(name_range, True, manager)
        if instance is None:
            continue
        explicit: list[str] = []
        has_wildcard = False
        index = 0
        for conn in port_connection_list(item):
            style = port_connection_style(conn)
            if style is BindingStyle.WILDCARD:
                has_wildcard = True
                continue
            if style is BindingStyle.EMPTY:
                index += 1
                continue
            position = node_position(manager, conn)
            if style is BindingStyle.ORDERED:
                port_index, index = index, index + 1
                port_name = None
                shorthand = False
            elif style is BindingStyle.NAMED:
                port_index = None
                port_name = named_port_connection_name(conn)
                if port_name is None:
                    continue
                explicit.append(port_name)
                shorthand = port_connection_expression(conn) is None and not named_port_connection_has_parentheses(conn)
            else:
                continue
            expr = port_connection_expression(conn)
            cast = neutral = differs = False
            capacity = None
            if shorthand:
                token_range = named_port_connection_name_range(conn)
                shape = None if token_range is None else leaf_for_range(token_range, True, manager)
                text = port_name
            elif expr is not None:
                shape, capacity, differs = build_shape_with_capacity(expr, manager)
                text = source_text_for_node(expr, vnode.tree)
                cast, neutral = has_explicit_signedness_cast(expr), is_sign_neutral_expression(expr)
            else:
                continue  # `.p()`: left open on purpose
            if position is not None:
                sites.append(PortConnectionSite(position, module, instance, name, child_name, style, port_name, port_index, shorthand, shape, text, (), cast, neutral, differs, capacity))
        if has_wildcard:
            position = node_position(manager, item)
            if position is not None:
                sites.append(PortConnectionSite(position, module, instance, name, child_name, BindingStyle.WILDCARD, explicit_ports=tuple(explicit)))
    return sites
