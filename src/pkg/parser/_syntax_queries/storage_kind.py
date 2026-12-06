"""Whether a declared signal is a net or a variable, from its declaration syntax.

The language gives a net and a variable different rules for being driven: several continuous drivers of a net are
resolved, while a variable accepts only one continuous driver and no mixture of continuous and procedural writes.
The answer is read from the declaration alone, so a name whose kind the syntax does not settle is reported as
unknown and not guessed.

The port rules are the standard's, and they differ from slang's for an input port with an explicit data type and no
`var`: the standard makes such a port a net of the default net type (an `input logic a` is an `input wire logic a`),
slang makes it a variable. The standard overrides slang. The standard states the rule for the ANSI header; it is
applied to a non-ANSI port declaration by analogy, because its text on non-ANSI declarations does not say."""

from typing import TYPE_CHECKING

from ..syntax_kinds import (
    ANSI_PORT_KINDS,
    DATA_DECLARATION_KINDS,
    IMPLICIT_TYPE_KIND,
    NET_DECLARATION_KINDS,
    NET_PORT_HEADER_KIND,
    PARAMETER_DECLARATION_KINDS,
    PORT_DECLARATION_KIND,
    VARIABLE_PORT_HEADER_KIND,
)
from ...vocabulary.symbols.port_direction import PortDirection
from ...vocabulary.symbols.storage_kind import StorageKind
from .declarators import _ansi_port_list_items, _explicit_port_direction, _inherited_port_direction

if TYPE_CHECKING:
    from ...walk.context import Context


def declarator_storage_kind(ctx: "Context") -> StorageKind | None:
    """A `StorageKind` for the declarator being defined, or None when the syntax does not say."""
    for ancestor in ctx.iter_ancestors():
        raw = ancestor.raw
        kind = getattr(raw, "kind", None)
        if kind in NET_DECLARATION_KINDS:
            return StorageKind.NET
        if kind in DATA_DECLARATION_KINDS:
            return StorageKind.VARIABLE
        if kind in ANSI_PORT_KINDS or kind == PORT_DECLARATION_KIND:
            return _port_storage_kind(raw, ctx)
        if kind in PARAMETER_DECLARATION_KINDS:
            return None
    return None


def _carries_kind(port: object) -> bool:
    """Whether a port's header states a direction, a net type, a `var` keyword or a data type of its own."""
    header = getattr(port, "header", None)
    data_type = getattr(header, "dataType", None)
    return (
        _explicit_port_direction(port) is not None
        or getattr(data_type, "kind", None) != IMPLICIT_TYPE_KIND
        or bool(getattr(data_type, "dimensions", ()))
        or bool(getattr(getattr(data_type, "signing", None), "valueText", ""))
        or any(getattr(getattr(header, name, None), "valueText", "") for name in ("netType", "varKeyword"))
    )


def _port_storage_kind(port: object, ctx: "Context") -> StorageKind | None:
    """A port that omits its own direction and type (`input logic a, b`: `b`) takes them from the nearest
    earlier port that states them."""
    source = port
    if getattr(port, "kind", None) in ANSI_PORT_KINDS and not _carries_kind(port):
        for sibling in _ansi_port_list_items(getattr(port, "parent", None), ctx):
            if sibling is port:
                break
            if _carries_kind(sibling):
                source = sibling
    header = getattr(source, "header", None)
    header_kind = getattr(header, "kind", None)
    if header_kind == NET_PORT_HEADER_KIND:
        return StorageKind.NET
    if header_kind != VARIABLE_PORT_HEADER_KIND:
        return None
    direction = _explicit_port_direction(source) or _inherited_port_direction(source, ctx)
    if getattr(getattr(header, "varKeyword", None), "valueText", ""):
        return StorageKind.VARIABLE
    if direction is PortDirection.REF:
        return StorageKind.VARIABLE
    if direction is not PortDirection.OUTPUT:
        # an input or inout port with the kind omitted is a net of the default net type, whatever its data type
        return StorageKind.NET
    # an output port with the kind omitted: a net for an implicit data type, a variable for an explicit one
    data_type = getattr(header, "dataType", None)
    return StorageKind.NET if getattr(data_type, "kind", None) == IMPLICIT_TYPE_KIND else StorageKind.VARIABLE
