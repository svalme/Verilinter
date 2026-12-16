"""Constant values a declarator gives at the default parameters: the value of a parameter's initializer and the
bounds of a packed vector's range.

These are structural facts of the declaration, not the compiler's values for an instance. `Symbol.value` and
`Symbol.msb`/`Symbol.lsb` carry them for the walk-time consumers that hold an entry in the principles register
(partial-drive bit coverage); a rule that judges a width or a bound asks the elaborated design instead.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from ...parser.syntax import declarator_owner_packed_dimensions
from .constant_evaluation import dimension_range_bounds, evaluate_constant_expression

if TYPE_CHECKING:
    from ...walk.context import Context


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


def declarator_packed_range(ctx: "Context") -> tuple[int | None, int | None]:
    """`(msb, lsb)` of the first packed dimension of the declarator, `(None, None)` when it has none or a bound
    is unknown."""
    dims = declarator_owner_packed_dimensions(ctx)
    if not dims:
        return None, None
    selector = getattr(getattr(dims[0], "specifier", None), "selector", None)
    scope = getattr(ctx, "scope", lambda: None)()
    return dimension_range_bounds(selector, scope) or (None, None)
