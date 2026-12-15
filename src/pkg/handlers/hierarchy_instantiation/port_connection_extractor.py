from __future__ import annotations

from typing import Any

from ...parser.syntax import named_port_connection_has_parentheses, named_port_connection_name, node_location, port_connection_expression, port_connection_list, port_connection_style, simple_identifier_text, source_text_for_node
from ...semantic.models import PortConnection
from ...vocabulary.symbols.binding_style import BindingStyle, InstanceConnectionStyle

class PortConnectionExtractor:
    """Extracts typed port connection records and connection style from an instance item."""

    def extract(
        self,
        item: Any,
        tree: Any,
    ) -> tuple[list[PortConnection], InstanceConnectionStyle]:
        connections: list[PortConnection] = []
        connection_kinds: set[BindingStyle] = set()

        for conn in port_connection_list(item):
            binding = port_connection_style(conn)
            if binding is BindingStyle.NAMED:
                port_name = named_port_connection_name(conn)
                expr = port_connection_expression(conn)
                has_open_paren = named_port_connection_has_parentheses(conn)
                is_shorthand = expr is None and not has_open_paren
                if expr is not None:
                    expr_text = source_text_for_node(expr, tree)
                    expr_name = simple_identifier_text(expr_text)
                elif is_shorthand:
                    expr_text = port_name
                    expr_name = port_name
                else:
                    expr_text = None
                    expr_name = None
                connections.append(
                    PortConnection(
                        kind=BindingStyle.NAMED,
                        port_name=port_name,
                        expr_text=expr_text,
                        expr_name=expr_name,
                        location=node_location(conn, tree),
                        is_shorthand=is_shorthand,
                        expr_node=expr,
                    )
                )
                connection_kinds.add(BindingStyle.NAMED)
            elif binding is BindingStyle.ORDERED:
                expr = port_connection_expression(conn)
                expr_text = source_text_for_node(expr, tree) if expr is not None else None
                connections.append(
                    PortConnection(
                        kind=BindingStyle.ORDERED,
                        expr_text=expr_text,
                        expr_name=simple_identifier_text(expr_text),
                        location=node_location(conn, tree),
                        expr_node=expr,
                    )
                )
                connection_kinds.add(BindingStyle.ORDERED)
            elif binding is BindingStyle.WILDCARD:
                connections.append(
                    PortConnection(
                        kind=BindingStyle.WILDCARD,
                        location=node_location(conn, tree),
                    )
                )
                connection_kinds.add(BindingStyle.WILDCARD)
            elif binding is BindingStyle.EMPTY:
                connections.append(
                    PortConnection(
                        kind=BindingStyle.EMPTY,
                        location=node_location(conn, tree),
                    )
                )

        explicit_kinds = connection_kinds - {BindingStyle.WILDCARD}
        if len(explicit_kinds) > 1:
            style = InstanceConnectionStyle.MIXED
        elif explicit_kinds:
            style = InstanceConnectionStyle(next(iter(explicit_kinds)))
        elif BindingStyle.WILDCARD in connection_kinds:
            style = InstanceConnectionStyle.WILDCARD
        else:
            style = InstanceConnectionStyle.EMPTY

        return connections, style
