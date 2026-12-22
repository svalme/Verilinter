"""Builds the select site of a named vector from the walk.

The site holds the leaf of the vector, the number of leading selectors that pick an element of an unpacked array with the shape
of each index, and the shapes of the constant parts of the selectors that index its packed dimensions; the range of each
dimension, the size of the array and the values come from the elaborated design when the site is judged. A parameter or localparam is not a site: an override can give it a
value of any width, so no select of it is judged.
"""
from __future__ import annotations

from ...analysis.expressions.literal_folding import is_literal_expression
from ...analysis.expressions.width_shapes.builder import build_shape, leaf_for_range
from ...analysis.expressions.width_shapes.model import Leaf
from ...analysis.expressions.site_guards import guards_above
from ...analysis.indexing.select_sites import ElementSelect, SelectSelector, SelectWidthSite
from ...parser.syntax import (
    SelectShape,
    element_select_index_or_range,
    identifier_select_base_and_selectors,
)
from ...source_keys.keys import ModuleKey, joined_range, node_position, normal_path
from ..name_lookup import named_symbol
from .index_site_collection import is_integer_text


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
    if symbol is None or symbol.is_compile_time_constant:
        return None
    unpacked = len(getattr(symbol, "unpacked_dimensions", ()))
    parts = []
    fixed_bounds = _has_literal_bounds(symbol)
    for dimension, selector in enumerate(selectors[unpacked:]):
        unwrapped = element_select_index_or_range(selector)
        if unwrapped is None:
            continue
        shape, payload = unwrapped
        operands = _operands(shape, payload, manager)
        if operands is not None:
            parts.append(SelectSelector(dimension, shape, operands))
            fixed_bounds = fixed_bounds and _is_literal_selector(shape, payload)
    elements, elements_fixed = _element_selects(symbol, selectors[:unpacked], manager)
    base = _base_leaf(raw, selectors, unpacked, manager)
    position = node_position(manager, raw)
    if not (parts or elements) or base is None or position is None:
        return None
    fixed_bounds = (fixed_bounds or not parts) and elements_fixed
    return SelectWidthSite(position, module, base, unpacked, tuple(parts), guards_above(ctx, manager), fixed_bounds, elements)


def _element_selects(symbol: object, selectors: list, manager: object) -> tuple[tuple[ElementSelect, ...], bool]:
    """The bit selects among the leading `selectors` of an unpacked array that have an index shape and a written lowest index,
    and whether every one of them is made of literals over a declaration made of literals (no configuration makes it valid)."""
    declarations = getattr(symbol, "declarations", None)
    location = declarations[0] if declarations else None
    if not selectors or not location or "file" not in location:
        return (), True
    array = (normal_path(location["file"]), int(location.get("line", 0)), int(location.get("col", 0)))
    texts = symbol.unpacked_dimensions
    names_parameter = any(not is_integer_text(text) for pair in texts for text in pair)
    found = []
    fixed = not names_parameter
    for dimension, selector in enumerate(selectors):
        unwrapped = element_select_index_or_range(selector)
        low = _lowest_index(texts[dimension]) if dimension < len(texts) else None
        if unwrapped is None or unwrapped[0] is not SelectShape.BIT or low is None:
            continue
        index = build_shape(unwrapped[1], manager)
        if index is not None:
            found.append(ElementSelect(array, dimension, low, index, names_parameter))
            fixed = fixed and is_literal_expression(unwrapped[1])
    return tuple(found), fixed


def _lowest_index(pair: tuple[str, str]) -> int | None:
    """The lowest index a written unpacked dimension has, when its text gives it: two integer bounds give the smaller, and a
    bound of 0 is the lowest when the other is a name (`[N]` reads as `0` and `N`, `[N-1:0]` as written). Any other form has none."""
    left, right = pair
    if is_integer_text(left) and is_integer_text(right):
        return min(int(left), int(right))
    known = [int(text) for text in pair if is_integer_text(text)]
    return 0 if known == [0] else None


def _has_literal_bounds(symbol: object) -> bool:
    """Whether the vector is declared with packed ranges that are integer literals. A vector declared by a type name or with no
    written range is not read: its width may follow a parameter."""
    dimensions = getattr(symbol, "packed_dimensions", None)
    return bool(dimensions) and all(is_integer_text(text) for pair in dimensions for text in pair)


def _is_literal_selector(shape: SelectShape, payload: object) -> bool:
    """Whether the constant parts of one selector are literals alone: no name, so no configuration of any parameter changes them."""
    parts = [payload] if shape is SelectShape.BIT else list(payload) if shape is SelectShape.SIMPLE_RANGE else [payload[1]]
    return all(is_literal_expression(part) for part in parts)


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
