"""Module-instantiation shape queries: instance/type names, port connections,
and parameter overrides (named and ordered)."""

from ...vocabulary.symbols.binding_style import BindingStyle
from ..syntax_kinds import (
    EMPTY_PORT_CONNECTION_KIND,
    NAMED_PARAM_ASSIGNMENT_KIND,
    NAMED_PORT_CONNECTION_KIND,
    ORDERED_PARAM_ASSIGNMENT_KIND,
    ORDERED_PORT_CONNECTION_KIND,
    WILDCARD_PORT_CONNECTION_KIND,
)
from ..types import SyntaxNode
from ..node_access import kind_of


def instantiation_type_name(raw: object) -> str | None:
    type_node = getattr(raw, "type", None)
    value = getattr(type_node, "value", None)
    return value if isinstance(value, str) and value else None


def hierarchical_instance_name(raw: object) -> str | None:
    decl = getattr(raw, "decl", None)
    name = getattr(decl, "name", None)
    value = getattr(name, "value", None)
    return value if isinstance(value, str) and value else None


def hierarchical_instance_name_range(raw: object) -> object | None:
    """The source range of the name token of an instance (`u0` of `child u0 (...)`), or None when it has no name."""
    token = getattr(getattr(raw, "decl", None), "name", None)
    return getattr(token, "range", None)


def hierarchical_instance_list(raw: object) -> list[SyntaxNode]:
    """Return the instance nodes under a `HierarchyInstantiationSyntax`, or `[]`
    if the node has no recognizable instance list."""
    items = getattr(raw, "instances", None)
    if items is None:
        return []
    return [item for item in items if isinstance(item, SyntaxNode)]


def named_port_connection_name(raw: object) -> str | None:
    name = getattr(raw, "name", None)
    value = getattr(name, "value", None)
    return value if isinstance(value, str) and value else None


def named_port_connection_name_range(raw: object) -> object | None:
    """The source range of the name token of a named port connection (`p` of `.p(expr)` and of `.p`), or None."""
    return getattr(getattr(raw, "name", None), "range", None)


def port_connection_expression(raw: object) -> SyntaxNode | None:
    expr = getattr(raw, "expr", None)
    return expr if isinstance(expr, SyntaxNode) else None


def named_port_connection_has_parentheses(raw: object) -> bool:
    """Return True if a named port connection node explicitly includes parentheses."""
    return bool(getattr(raw, "openParen", None))


def parameter_override_expression(raw: object) -> SyntaxNode | None:
    """Return the expression syntax node for a parameter override, or None."""
    expr = getattr(raw, "expr", None)
    return expr if isinstance(expr, SyntaxNode) else None


def parameter_override_list(raw: object) -> list[SyntaxNode]:
    """Return the individual parameter-override syntax nodes from a
    `HierarchyInstantiationSyntax.parameters` field (`#(...)`), or `[]` if the
    instantiation has no parameter override list at all."""
    param_assignment = getattr(raw, "parameters", None)
    if param_assignment is None:
        return []
    items = getattr(param_assignment, "parameters", None)
    if items is None:
        return []
    return [item for item in items if isinstance(item, SyntaxNode)]


def port_connection_list(raw: object) -> list[SyntaxNode]:
    """Return the per-port connection nodes from a
    `HierarchicalInstanceSyntax.connections` field, or `[]` when absent."""
    items = getattr(raw, "connections", None)
    if items is None:
        return []
    return [item for item in items if isinstance(item, SyntaxNode)]


def is_port_connection_node(raw: object) -> bool:
    """True for a `NamedPortConnectionSyntax`/`OrderedPortConnectionSyntax`
    node -- one entry of a `HierarchicalInstanceSyntax.connections` list (see
    `port_connection_list`). Used by `enclosing_port_connection` to tell an
    identifier used to wire a net into an instance port apart from an
    ordinary read/write, since the connected port's direction (which side is
    actually driving the net) generally isn't resolvable at the point a
    single file is walked -- the instantiated module may be defined in
    another file, or simply not yet visited."""
    return kind_of(raw) in (
        NAMED_PORT_CONNECTION_KIND,
        ORDERED_PORT_CONNECTION_KIND,
    )


_PORT_CONNECTION_STYLES = {
    NAMED_PORT_CONNECTION_KIND: BindingStyle.NAMED,
    ORDERED_PORT_CONNECTION_KIND: BindingStyle.ORDERED,
    WILDCARD_PORT_CONNECTION_KIND: BindingStyle.WILDCARD,
    EMPTY_PORT_CONNECTION_KIND: BindingStyle.EMPTY,
}
_PARAMETER_OVERRIDE_STYLES = {
    NAMED_PARAM_ASSIGNMENT_KIND: BindingStyle.NAMED,
    ORDERED_PARAM_ASSIGNMENT_KIND: BindingStyle.ORDERED,
}


def port_connection_style(raw: object) -> BindingStyle | None:
    """How one entry of an instance's port list is written (by name, by position, `.*`, or empty), or None when `raw` is
    not an entry of a port list."""
    return _PORT_CONNECTION_STYLES.get(kind_of(raw))


def parameter_override_style(raw: object) -> BindingStyle | None:
    """How one entry of an instance's parameter list is written (by name or by position), or None when `raw` is not an
    entry of a parameter list."""
    return _PARAMETER_OVERRIDE_STYLES.get(kind_of(raw))


def named_parameter_override_name(raw: object) -> str | None:
    name = getattr(raw, "name", None)
    value = getattr(name, "value", None)
    return value if isinstance(value, str) and value else None
