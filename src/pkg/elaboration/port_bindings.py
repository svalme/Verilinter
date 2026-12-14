"""The ports of one instance as the compiler elaborated them, for `Combination.ports`."""
from __future__ import annotations

from collections.abc import Callable

import pyslang as sl

from ..source_keys.keys import ModuleKey
from ..vocabulary.symbols.port_direction import PortDirection
from .module_combos import ExpressionEntry, PortBinding

_EXPLICIT_CONVERSION = sl.ConversionKind.Explicit
_INVALID = sl.ExpressionKind.Invalid
_DIRECTIONS = {
    sl.ArgumentDirection.In: PortDirection.INPUT,
    sl.ArgumentDirection.Out: PortDirection.OUTPUT,
    sl.ArgumentDirection.InOut: PortDirection.INOUT,
    sl.ArgumentDirection.Ref: PortDirection.REF,
}


def _bound_by_wildcard(syntax: object) -> tuple[bool, set[str]]:
    """Whether the instance's port list holds `.*`, and the names of the ports it writes by name (an empty `.p()` is one)."""
    wildcard = False
    named: set[str] = set()
    for connection in syntax.connections:
        if connection.kind == sl.SyntaxKind.WildcardPortConnection:
            wildcard = True
        elif connection.kind == sl.SyntaxKind.NamedPortConnection:
            named.add(connection.name.valueText)
    return wildcard, named


def _typed_by_type_parameter(port: object) -> bool:
    """Whether a port is declared with a type parameter of its module (`input data_t d`)."""
    internal = port.internalSymbol
    declared = getattr(internal, "declaredType", None)
    type_syntax = None if declared is None else declared.typeSyntax
    if type_syntax is None or type_syntax.kind != sl.SyntaxKind.NamedType or internal.parentScope is None:
        return False
    found = internal.parentScope.find(str(type_syntax).strip())
    return found is not None and found.kind == sl.SymbolKind.TypeParameter


def connected_operand(expression: object) -> object | None:
    """The expression a port connection names, with the assignment compiler wraps an output in and the implicit conversion it
    wraps an input in taken off, or None when nothing is connected or the result is not an integral vector."""
    node = expression
    if node is not None and node.kind == sl.ExpressionKind.Assignment:
        node = node.left
    while node is not None and node.kind == sl.ExpressionKind.Conversion and node.conversionKind != _EXPLICIT_CONVERSION:
        node = node.operand
    if node is None or node.type is None or not node.type.isIntegral:
        return None
    return node


def _written_in(expression: object, syntax: object) -> bool:
    """Whether the text of `expression` lies inside the instance's own port list. A connection the instance wrote (a name, an
    expression, the `.*` token) does; the default value of a port is written in the module's declaration."""
    inner, outer = expression.sourceRange, syntax.sourceRange
    return inner.start.buffer == outer.start.buffer and outer.start.offset <= inner.start.offset and inner.end.offset <= outer.end.offset


def port_bindings(
    instance: object, child: ModuleKey | None, entry_of: Callable[[object], ExpressionEntry], array_size: int = 1
) -> tuple[PortBinding, ...]:
    """The ports of `instance` in the order its module declares them. `entry_of` gives the entry of an expression, and
    `array_size` is the number of instances in the array the instance is an element of."""
    wildcard, named = _bound_by_wildcard(instance.syntax)
    bindings = []
    for connection in instance.portConnections:
        port = connection.port
        if port.kind == sl.SymbolKind.InterfacePort:
            bindings.append(PortBinding(port.name, None, None, None, False, True, child, None, False, array_size))
            continue
        port_type = port.type
        integral = port_type is not None and port_type.isIntegral
        operand = None
        operand_four_state = None
        expression = connection.expression
        # an expression the compiler could not make (an undeclared name) has no range of its own: it is the connection the instance wrote
        uses_default = expression is not None and expression.kind != _INVALID and not _written_in(expression, instance.syntax)
        if wildcard and port.name not in named and not uses_default:
            node = connected_operand(connection.expression)
            operand = None if node is None else entry_of(node)
            operand_four_state = None if node is None else bool(node.type.isFourState)
        bindings.append(
            PortBinding(
                port.name,
                _DIRECTIONS.get(port.direction, PortDirection.INPUT),
                port_type.bitWidth if integral else None,
                bool(port_type.isSigned) if integral else None,
                _typed_by_type_parameter(port),
                False,
                child,
                operand,
                uses_default,
                array_size,
                bool(port_type.isFourState) if integral else None,
                operand_four_state,
                integral or port_type is None or port_type.kind == sl.SymbolKind.ErrorType,
            )
        )
    return tuple(bindings)
