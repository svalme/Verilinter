"""Builds the case items site of a case statement from the walk: each item as a literal pattern, a shape or a range."""
from __future__ import annotations

from ...analysis.case_coverage.case_bit_patterns import literal_pattern
from ...analysis.case_coverage.case_items import CaseItem, CaseItemsSite, PatternItem, RangeItem, ValueItem
from ...analysis.expressions.width_shapes.builder import build_shape, leaf_for_range
from ...constructs.case_statement import case_statement_view
from ...parser.syntax import CasePragma, case_item_range_bounds, iter_name_nodes, unwrap_parentheses
from ...source_keys.keys import ModuleKey, node_position
from ...vocabulary.expressions.case_style import CaseStyle


def case_items_site(vnode: object, manager: object, module: ModuleKey | None) -> CaseItemsSite | None:
    """The site of `vnode` when it is a case statement with items to compare (two or more), or with a `full_case` pragma whose
    coverage can be judged, else None (also None for a `case ... matches` statement, whose items are patterns, and for a
    statement with no position)."""
    case = case_statement_view(vnode.raw)
    style = None if case is None else case.style
    if case is None or style is None:
        return None
    items: list[CaseItem] = []
    written = 0
    for item in case.items:
        for expression in case.expressions_of(item):
            written += 1
            built = _item_of(expression, style, manager)
            if built is not None:
                items.append(built)
    pragmas = case.pragmas(vnode.tree)
    full_case = CasePragma.FULL_CASE in pragmas
    selector = None
    if full_case and not case.has_default and items and len(items) == written:
        selector = build_shape(case.selector, manager)
    position = node_position(manager, vnode.raw, case.keyword_location)
    if (len(items) < 2 and selector is None) or position is None:
        return None
    return CaseItemsSite(position, module, style, tuple(items), full_case, CasePragma.PARALLEL_CASE in pragmas, selector)


def _item_of(expression: object, style: CaseStyle, manager: object) -> CaseItem | None:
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
        return PatternItem(text, *pattern)
    shape = build_shape(unwrapped, manager)
    names = [leaf_for_range(node.sourceRange, True, manager) for node in iter_name_nodes(unwrapped)]
    if shape is None or any(name is None for name in names):
        return None
    return ValueItem(text, shape, tuple(names))
