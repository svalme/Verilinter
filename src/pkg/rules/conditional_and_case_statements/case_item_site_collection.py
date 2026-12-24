"""Builds the case items site of a case statement from the walk: each item as a literal pattern, a shape or a range."""
from __future__ import annotations

from ...analysis.case_coverage.case_items import CaseItem, CaseItemsSite
from ...analysis.case_coverage.item_builder import case_item_of
from ...analysis.expressions.width_shapes.builder import build_shape
from ...constructs.case_statement import case_statement_view
from ...parser.syntax import CasePragma
from ...source_keys.keys import ModuleKey, node_position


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
            built = case_item_of(expression, style, manager)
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
