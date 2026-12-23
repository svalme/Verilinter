"""The indices a generate loop writes, read from the shape of the selector and the loop header instead of one iteration at a time.

A selector such as `out[2*i+1]` or `out[4*i +: 4]` is a straight line in the genvar: its first index and the distance between the
indices of two iterations give every index the loop reaches without listing the iterations. When that distance is no more than
the width of one select, the indices together are one unbroken range, so the set is known however many times the loop runs. A
distance larger than the width leaves gaps that one interval cannot describe, and it is not read here.
"""
from __future__ import annotations

from ...parser.syntax import Arithmetic, SelectShape, arithmetic_parts, comparison_operands, element_select_index_or_range, identifier_name
from .loops import Binding, evaluate_under, loop_constant_step, loop_variable
from ...parser.syntax import unwrap_parentheses

Affine = tuple[int, int]  # slope and offset: the value is `slope * genvar + offset`
Interval = tuple[int, int]

MAX_EXPRESSION_DEPTH = 256  # an expression nested deeper than this is not read

_FLIPPED = {"<": ">", "<=": ">=", ">": "<", ">=": "<="}


def affine_form(expr: object, genvar: str, scope: object, binding: Binding, depth: int = 0) -> Affine | None:
    """`expr` as `slope * genvar + offset`, or None when it is anything else: a product of two terms that both use the genvar,
    a modulo, a division, a shift, a function call or a name whose value is not a constant under `binding`."""
    if depth >= MAX_EXPRESSION_DEPTH:
        return None
    expr = unwrap_parentheses(expr)
    parts = arithmetic_parts(expr)
    if parts is None:
        if identifier_name(expr) == genvar:
            return (1, 0)
        value = evaluate_under(expr, scope, binding)
        return None if value is None else (0, value)
    operator, left, right = parts
    first = affine_form(left, genvar, scope, binding, depth + 1)
    if first is None:
        return None
    if operator is Arithmetic.NEGATE:
        return (-first[0], -first[1])
    second = affine_form(right, genvar, scope, binding, depth + 1)
    if second is None:
        return None
    if operator is Arithmetic.ADD:
        return (first[0] + second[0], first[1] + second[1])
    if operator is Arithmetic.SUBTRACT:
        return (first[0] - second[0], first[1] - second[1])
    if first[0] and second[0]:
        return None
    return (first[0] * second[1] + second[0] * first[1], first[1] * second[1])


def loop_trip(loop: object, scope: object, outer: Binding) -> tuple[int, int, int] | None:
    """`(first value, change per iteration, number of iterations)` of a loop whose header is `i = start; i < bound; i += step`
    (or `<=`, `>`, `>=`, and the bound written first), computed without running it. None for any other header, a step of
    zero, a step that moves away from the bound, or a loop that does not run."""
    name = loop_variable(loop)
    if name is None:
        return None
    start = evaluate_under(getattr(loop, "initialExpr", None), scope, outer)
    step = loop_constant_step(loop, name, scope, outer)
    compared = comparison_operands(unwrap_parentheses(getattr(loop, "stopExpr", None)))
    if start is None or not step or compared is None:
        return None
    left, right, operator = compared
    if identifier_name(unwrap_parentheses(left)) == name:
        bound_expr = right
    elif identifier_name(unwrap_parentheses(right)) == name and operator in _FLIPPED:
        bound_expr, operator = left, _FLIPPED[operator]
    else:
        return None
    bound = evaluate_under(bound_expr, scope, outer)
    if bound is None:
        return None
    if step > 0 and operator in ("<", "<="):
        distance = bound - start + (1 if operator == "<=" else 0)
        count = -(-distance // step)
    elif step < 0 and operator in (">", ">="):
        distance = start - bound + (1 if operator == ">=" else 0)
        count = -(-distance // -step)
    else:
        return None
    return (start, step, count) if count > 0 else None


def selector_interval(selector: object, loop: object, scope: object, outer: Binding) -> Interval | None:
    """The one interval of indices that `selector` (`[expr]`, `[expr +: w]` or `[expr -: w]`) reaches over every iteration of
    `loop`, given the values `outer` of the loops around it; None when the selector or the header is not read here, or when
    the indices of two iterations are further apart than one select is wide."""
    genvar = loop_variable(loop)
    unwrapped = element_select_index_or_range(selector)
    trip = loop_trip(loop, scope, outer)
    if genvar is None or unwrapped is None or trip is None:
        return None
    shape, payload = unwrapped
    if shape is SelectShape.BIT:
        base_expr, width = payload, 1
    elif shape in (SelectShape.ASCENDING, SelectShape.DESCENDING):
        base_expr = payload[0]  # type: ignore[index]
        width = evaluate_under(payload[1], scope, outer)  # type: ignore[index]
    else:
        return None
    form = affine_form(base_expr, genvar, scope, outer)
    if form is None or width is None or width <= 0:
        return None
    start, step, count = trip
    slope, offset = form
    distance = slope * step
    if count > 1 and abs(distance) > width:
        return None
    first = slope * start + offset
    low, high = sorted((first, first + distance * (count - 1)))
    return (low - width + 1, high) if shape is SelectShape.DESCENDING else (low, high + width - 1)
