"""Builds the select site of a named vector from the walk.

The site holds the leaf of the vector, the number of leading selectors that pick an element of an unpacked array, and the
shapes of the constant parts of the selectors that index its packed dimensions; the range of each dimension and the values
come from the elaborated design when the site is judged. A parameter or localparam is not a site: an override can give it a
value of any width, so no select of it is judged.
"""
from __future__ import annotations

from ...analysis.expressions.width_shape_builder import build_shape, leaf_for_range
from ...analysis.expressions.width_shapes import Leaf
from ...analysis.indexing.select_sites import SelectGuard, SelectSelector, SelectWidthSite
from ...parser.syntax import SelectShape, element_select_index_or_range, guarded_arm, identifier_select_base_and_selectors, plain_condition
from ...source_keys.keys import ModuleKey, joined_range, node_position
from ..name_lookup import named_symbol


def is_select_of_name(raw: object) -> bool:
    """Whether `raw` is a select written on a plain name (`a[2]`, `a[6:3]`, `a[3+:4]`): the only construct a site is made of."""
    return identifier_select_base_and_selectors(raw) is not None


def select_width_site(vnode: object, ctx: object, manager: object, module: ModuleKey | None) -> SelectWidthSite | None:
    """The site of `vnode` when it is a select of a named signal with at least one selector after its unpacked ones, else
    None (also None for a parameter, an unknown name, or a construct with no position)."""
    raw = vnode.raw
    found = identifier_select_base_and_selectors(raw)
    scope = getattr(ctx, "scope", lambda: None)()
    if found is None or scope is None:
        return None
    name, selectors = found
    symbol = named_symbol(scope, name)
    if symbol is None or symbol.is_compile_time_constant or not isinstance(symbol.bit_width, int):
        return None
    unpacked = len(getattr(symbol, "unpacked_dimensions", ()))
    parts = []
    for dimension, selector in enumerate(selectors[unpacked:]):
        unwrapped = element_select_index_or_range(selector)
        if unwrapped is None:
            continue
        shape, payload = unwrapped
        operands = _operands(shape, payload, manager)
        if operands is not None:
            parts.append(SelectSelector(dimension, shape, operands))
    base = _base_leaf(raw, selectors, unpacked, manager)
    position = node_position(manager, raw)
    if not parts or base is None or position is None:
        return None
    return SelectWidthSite(position, module, base, unpacked, tuple(parts), _guards(ctx, manager))


def _guards(ctx: object, manager: object) -> tuple[SelectGuard, ...]:
    """The conditions above the select (`c ? x[i] : y`, `if (c) ... x[i]`) with the arm it is in, innermost first. A condition
    that is not one plain expression, or has no key, is left out: the select is then judged as if it were not guarded."""

    def guard_of(ancestor: object, child: object) -> SelectGuard | None:
        arm = guarded_arm(ancestor.raw, child.raw)
        condition = plain_condition(ancestor.raw) if arm is not None else None
        if condition is None:
            return None
        shape = build_shape(condition, manager)
        leaf = shape if isinstance(shape, Leaf) else leaf_for_range(condition.sourceRange, False, manager)
        return None if leaf is None else SelectGuard(leaf, arm)

    return ctx.collect_above("select_guards", guard_of)


def _base_leaf(raw: object, selectors: list, unpacked: int, manager: object):
    """The leaf the selectors index. With no unpacked dimension it is the name, which the compiler keys by the whole select;
    otherwise it is the element the leading selectors pick, written from the start of the name to the end of the last of them."""
    if not unpacked:
        return leaf_for_range(raw.sourceRange, True, manager)
    if len(selectors) < unpacked:
        return None
    return leaf_for_range(joined_range(raw, selectors[unpacked - 1]), False, manager)


def _operands(shape: SelectShape, payload: object, manager: object) -> tuple | None:
    """The shapes of the constant parts of one selector, or None when one of them has none."""
    if shape is SelectShape.BIT:
        built = [build_shape(payload, manager)]
    elif shape is SelectShape.SIMPLE_RANGE:
        built = [build_shape(payload[0], manager), build_shape(payload[1], manager)]
    else:
        built = [build_shape(payload[1], manager)]  # the width: the base of an indexed part select is not read
    return None if any(part is None for part in built) else tuple(built)
