"""Scope-aware width, packed range, and constant-initializer evaluation for declarators."""
from __future__ import annotations

from typing import TYPE_CHECKING

from ...parser.syntax import (
    declarator_is_parameter,
    declarator_owner_data_type,
    declarator_owner_packed_dimensions,
)
from ...parser.syntax_kinds import IMPLICIT_TYPE_KIND, NAMED_TYPE_KIND
from .constant_evaluation import (
    dimension_range_bounds,
    dimension_range_width,
    evaluate_constant_expression,
    product_of_range_widths,
)
from .type_widths import named_type_dimensions_width
from ...parser.node_access import kind_of

if TYPE_CHECKING:
    from ...walk.context import Context


def _dimension_selector(dimension: object) -> object | None:
    """The selector of a dimension, `[msb:lsb]` or a single size, or None when it has none."""
    return getattr(getattr(dimension, "specifier", None), "selector", None)


def declarator_initializer_value(raw: object, scope: object = None) -> int | None:
    """Return a declarator's initializer expression constant-folded to an
    `int` (via `evaluate_constant_expression`), else `None` -- used to populate
    `Symbol.value` for `parameter`/`localparam` declarators whose RHS is a
    resolvable constant expression."""

    initializer = getattr(raw, "initializer", None)
    expr = getattr(initializer, "expr", None)
    if expr is None:
        return None
    return evaluate_constant_expression(expr, scope=scope)


def declarator_named_type_dimensions_width(ctx: "Context") -> int | None:
    """The bits that the packed dimensions after a type name give (`s_t [1:0] x` gives 2), 1 when there are
    none, or None when the declaration has no type name or a dimension is unknown."""

    data_type = declarator_owner_data_type(ctx)
    if kind_of(data_type) != NAMED_TYPE_KIND:
        return None
    return named_type_dimensions_width(getattr(data_type, "name", None), getattr(ctx, "scope", lambda: None)())


def declarator_packed_dimension_widths(ctx: "Context") -> list[int | None]:
    """Return [width, ...] for each packed dimension of the declarator."""
    dims = declarator_owner_packed_dimensions(ctx)
    if not dims:
        return []

    scope = getattr(ctx, "scope", lambda: None)()
    return [dimension_range_width(_dimension_selector(dim), scope) for dim in dims]


def declarator_unpacked_dimension_widths(raw: object, scope: object = None) -> list[int | None]:
    """Return [size, ...] element count for each unpacked dimension of the declarator."""
    dims = getattr(raw, "dimensions", None)
    if not dims:
        return []

    result: list[int | None] = []
    for dim in dims:
        selector = _dimension_selector(dim)
        if selector is None:
            result.append(None)
        elif getattr(selector, "left", None) is not None and getattr(selector, "right", None) is not None:
            # A range that is present but unknown stays unknown; it is not read as a size.
            result.append(dimension_range_width(selector, scope))
        else:
            result.append(evaluate_constant_expression(getattr(selector, "expr", None), scope=scope))
    return result


def declarator_bit_width(ctx: "Context") -> int | None:
    dims = declarator_owner_packed_dimensions(ctx)
    if dims:
        scope = getattr(ctx, "scope", lambda: None)()
        return product_of_range_widths((_dimension_selector(dim) for dim in dims), scope)

    # When there are no packed dimensions, determine scalar width directly from AST keyword
    dt = declarator_owner_data_type(ctx)
    if dt is not None:
        kw = getattr(getattr(dt, "keyword", None), "valueText", None)
        if kw in ("integer", "int"):
            return 32
        if kw in ("time", "longint"):
            return 64
        if kw in ("shortint",):
            return 16
        if kw in ("byte",):
            return 8
        if kind_of(dt) == IMPLICIT_TYPE_KIND and declarator_is_parameter(ctx):
            # `parameter N = 4` has the width of its value, not a declared one.
            return None
        if kw in ("logic", "bit", "reg", "wire") or kind_of(dt) == IMPLICIT_TYPE_KIND:
            return 1

    return None


def declarator_packed_range(ctx: "Context") -> tuple[int | None, int | None]:
    dims = declarator_owner_packed_dimensions(ctx)
    if dims:
        scope = getattr(ctx, "scope", lambda: None)()
        return dimension_range_bounds(_dimension_selector(dims[0]), scope) or (None, None)

    # When there are no packed dimensions, a declared scalar signal has implicit range (0, 0)
    width = declarator_bit_width(ctx)
    if width == 1:
        return 0, 0
    return None, None
