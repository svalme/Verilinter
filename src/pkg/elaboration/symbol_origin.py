"""How the type of a named constant came about, read from a compiled symbol."""
from __future__ import annotations

import pyslang as sl

from .type_origin import TypeOrigin


def origin_of(symbol: object) -> TypeOrigin | None:
    """How the type of a named constant came about, or None for a name that is not a parameter or an enum member.

    A parameter or localparam with no type and no range takes the type of its final value,
    which an override can change, so nobody declared its width (`FROM_VALUE`). A member of an enum with no base
    type has the base type `int`, which the language supplies (`LANGUAGE_DEFAULT`). Anything else with a
    type or a range written on it has `WRITTEN`."""
    kind = symbol.kind
    if kind == sl.SymbolKind.EnumValue:
        syntax = symbol.type.syntax
        no_base = syntax is not None and syntax.kind == sl.SyntaxKind.EnumType and syntax.baseType is None
        return TypeOrigin.LANGUAGE_DEFAULT if no_base else TypeOrigin.WRITTEN
    if kind == sl.SymbolKind.Parameter:
        syntax = symbol.declaredType.typeSyntax
        from_value = syntax is not None and syntax.kind == sl.SyntaxKind.ImplicitType and not syntax.dimensions
        return TypeOrigin.FROM_VALUE if from_value else TypeOrigin.WRITTEN
    return None
