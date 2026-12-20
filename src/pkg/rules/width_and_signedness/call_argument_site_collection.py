"""Builds the sites of the actual arguments of one call from the walk."""
from __future__ import annotations

from ...analysis.call_arguments.call_argument_sites import CallArgumentSite
from ...analysis.expressions.site_guards import guards_above
from ...analysis.expressions.width_shapes.builder import build_shape_with_capacity, condition_leaf
from ...analysis.expressions.width_shapes.model import ExprShape
from ...parser.syntax import (
    argument_expression,
    has_explicit_signedness_cast,
    invocation_argument_items,
    invocation_callee,
    is_concatenation_expression,
    is_named_argument,
    is_ordered_argument,
    is_sign_neutral_expression,
    is_system_invocation,
    named_argument_name,
    source_text_for_node,
    unwrap_parentheses,
)
from ...source_keys.keys import ModuleKey, node_position
from ...vocabulary.symbols.binding_style import BindingStyle


def call_argument_sites(vnode: object, ctx: object, manager: object, module: ModuleKey | None) -> list[CallArgumentSite]:
    """The sites of the arguments of the call `vnode`, in the order they are written.

    An ordered argument has a site with its position in the list (an empty position counts, so the index is the formal's), a
    named argument has one with the name of its formal. An empty position and `.a()` have none, and a call of a system
    function or task has none."""
    if is_system_invocation(vnode.raw):
        return []
    callee = source_text_for_node(invocation_callee(vnode.raw), vnode.tree)
    if callee is None:
        return []
    guards = guards_above(ctx, manager)
    sites: list[CallArgumentSite] = []
    for index, item in enumerate(invocation_argument_items(vnode.raw)):
        expr = argument_expression(item)
        if expr is None:
            continue
        if is_ordered_argument(item):
            style, formal_name, argument_index = BindingStyle.ORDERED, None, index
        elif is_named_argument(item):
            formal_name = named_argument_name(item)
            if formal_name is None:
                continue
            style, argument_index = BindingStyle.NAMED, None
        else:
            continue
        argument = condition_leaf(expr, manager)  # the written expression with the parentheses around it removed: the compiler's range
        position = node_position(manager, item)
        if argument is None or position is None:
            continue
        shape, capacity, differs = build_shape_with_capacity(expr, manager)
        sites.append(
            CallArgumentSite(
                position,
                module,
                argument,
                callee,
                style,
                formal_name,
                argument_index,
                shape,
                source_text_for_node(expr, vnode.tree),
                has_explicit_signedness_cast(expr),
                is_sign_neutral_expression(expr),
                differs,
                capacity,
                is_concatenation_expression(unwrap_parentheses(expr)),
                guards,
            )
        )
    return sites
