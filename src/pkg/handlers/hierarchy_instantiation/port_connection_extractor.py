from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable

from ...parser.syntax import (
    is_sign_neutral_expression,
    named_port_connection_has_parentheses,
    named_port_connection_name,
    node_location,
    port_connection_expression,
    port_connection_list,
    port_connection_style,
    is_context_determined_expression,
    is_width_adaptive_operand,
    natural_expression_width_and_signed,
    simple_identifier_text,
    source_text_for_node,
)
from ...semantic.expr_type import WidthDetermination
from ..identifier_name.symbol_resolver import symbol_named
from ...semantic.models import PortConnection
from ...vocabulary.symbols.binding_style import BindingStyle, InstanceConnectionStyle

if TYPE_CHECKING:
    from ...semantic.scope import Scope


def _determination_of(expr: Any) -> WidthDetermination:
    if is_width_adaptive_operand(expr):
        return WidthDetermination.ADAPTS
    return WidthDetermination.of(is_context_determined_expression(expr))


class PortConnectionExtractor:
    """Extracts typed port connection records and connection style from an instance item."""

    def __init__(
        self,
        width_resolver: Callable[..., tuple[int | None, bool | None]] | None = None,
    ) -> None:
        self.width_resolver = (
            width_resolver if width_resolver is not None else natural_expression_width_and_signed
        )

    def _expression_type(self, scope: Scope | None, expr: Any, tree: Any) -> tuple[int | None, bool | None]:
        """Width and signedness of a connected expression; signedness is None where it cannot matter."""
        width, signed = self.width_resolver(scope, expr, tree)
        return width, None if is_sign_neutral_expression(expr) else signed

    def extract(
        self,
        item: Any,
        tree: Any,
        scope: Scope | None = None,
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
                    expr_width, expr_signed = self._expression_type(scope, expr, tree)
                elif is_shorthand:
                    expr_text = port_name
                    expr_name = port_name
                    sym = symbol_named(scope, port_name)
                    if sym is not None:
                        expr_width, expr_signed = sym.whole_width, sym.is_signed
                    else:
                        expr_width, expr_signed = None, None
                else:
                    expr_text = None
                    expr_name = None
                    expr_width, expr_signed = None, None
                connections.append(
                    PortConnection(
                        kind=BindingStyle.NAMED,
                        port_name=port_name,
                        expr_text=expr_text,
                        expr_name=expr_name,
                        expr_width=expr_width,
                        expr_signed=expr_signed,
                        location=node_location(conn, tree),
                        is_shorthand=is_shorthand,
                        expr_determination=_determination_of(expr),
                        expr_node=expr,
                    )
                )
                connection_kinds.add(BindingStyle.NAMED)
            elif binding is BindingStyle.ORDERED:
                expr = port_connection_expression(conn)
                expr_text = source_text_for_node(expr, tree) if expr is not None else None
                expr_width, expr_signed = (
                    self._expression_type(scope, expr, tree)
                    if expr is not None
                    else (None, None)
                )
                connections.append(
                    PortConnection(
                        kind=BindingStyle.ORDERED,
                        expr_text=expr_text,
                        expr_name=simple_identifier_text(expr_text),
                        expr_width=expr_width,
                        expr_signed=expr_signed,
                        location=node_location(conn, tree),
                        expr_determination=_determination_of(expr),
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
