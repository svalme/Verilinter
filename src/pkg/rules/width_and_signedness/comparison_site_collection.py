"""Builds the width-check site of a comparison from the walk: the part of the site that needs the scope.

The kind of an operand (a literal, a named constant, a width-bounded or a computed value) and whether a name is a constant
no instance can override are read from the declarations in scope, so the site is built where the scope exists, from the
same classification the comparison rules use (`classify_operand`).
"""
from __future__ import annotations

from ...analysis.comparisons.comparison_sites import ComparisonOperand, ComparisonOperator, ComparisonWidthSite
from ...analysis.expressions.width_shape_builder import build_shape
from ...analysis.structures.loop_variables import is_non_negative_loop_variable
from ...parser.syntax import comparison_operands
from ...source_keys.keys import ModuleKey, operator_anchor, source_position
from .operand import classify_operand


def _operand(expr: object, scope: object, tree: object, manager: object, cache: object) -> ComparisonOperand:
    return classify_operand(scope, expr, tree, cache=cache).as_site_operand(
        build_shape(expr, manager), is_non_negative_loop_variable(expr)
    )


def comparison_width_site(vnode: object, ctx: object, manager: object, module: ModuleKey | None) -> ComparisonWidthSite | None:
    """The site of `vnode` when it is a comparison with both operands, else None (also None when the construct has no
    position, because it was not written in a file)."""
    raw = vnode.raw
    operands = comparison_operands(raw)
    if operands is None:
        return None
    left, right, text = operands
    if left is None or right is None:
        return None
    operator = ComparisonOperator(text)
    anchor = operator_anchor(raw)
    position = source_position(manager, raw.sourceRange, anchor)
    if position is None:
        return None
    scope = ctx.scope()
    # text no macro wrote: the operator's own offset tells two comparisons that start together apart
    offset = None if anchor is None or position.origin is not None else anchor.offset
    return ComparisonWidthSite(
        position,
        module,
        operator,
        _operand(left, scope, vnode.tree, manager, ctx),
        _operand(right, scope, vnode.tree, manager, ctx),
        offset,
    )
