"""Builds one item of a case statement or of a generate `case` as a literal pattern, a shape or a range."""
from __future__ import annotations

from ...parser.syntax import case_item_range_bounds, iter_name_nodes, unwrap_parentheses
from ...vocabulary.expressions.case_style import CaseStyle
from ..expressions.width_shapes.builder import build_shape, leaf_for_range
from .case_bit_patterns import literal_pattern
from .case_items import CaseItem, PatternItem, RangeItem, ValueItem


def case_item_of(expression: object, style: CaseStyle, manager: object) -> CaseItem | None:
    unwrapped = unwrap_parentheses(expression)
    bounds = case_item_range_bounds(unwrapped) if style is CaseStyle.INSIDE else None
    if bounds is not None:
        low, high = build_shape(bounds[0], manager), build_shape(bounds[1], manager)
        text = leaf_for_range(bounds[0].sourceRange, False, manager)
        return None if low is None or high is None or text is None else RangeItem(text, low, high)
    text = leaf_for_range(unwrapped.sourceRange, False, manager)
    if text is None:
        return None
    pattern = literal_pattern(unwrapped)
    if pattern is not None:
        return PatternItem(text, pattern.width, pattern.bits)
    shape = build_shape(unwrapped, manager)
    names = [leaf_for_range(node.sourceRange, True, manager) for node in iter_name_nodes(unwrapped)]
    if shape is None or any(name is None for name in names):
        return None
    return ValueItem(text, shape, tuple(names))
