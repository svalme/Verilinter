"""Builds the width-check site of a case statement from the walk: the part of the site that needs no elaborated design."""
from __future__ import annotations

from ...analysis.case_coverage.case_sites import CaseWidthSite, ItemCoverage
from ...analysis.expressions.width_shape_builder import build_shape
from ...constructs.case_statement import case_statement_view
from ...parser.syntax import CasePragma
from ...source_keys.keys import ModuleKey, node_position


def case_width_site(vnode: object, manager: object, module: ModuleKey | None) -> CaseWidthSite | None:
    """The site of `vnode` when it is a case statement with a `full_case` or `parallel_case` pragma, else None (also None when
    the statement has no position, because it was not written in a file)."""
    case = case_statement_view(vnode.raw)
    if case is None:
        return None
    pragmas = case.pragmas(vnode.tree)
    if not pragmas:
        return None
    parallel_fails = CasePragma.PARALLEL_CASE in pragmas and case.has_overlapping_items
    coverage = case.item_coverage if CasePragma.FULL_CASE in pragmas else None
    selector = None if coverage is None else build_shape(case.selector, manager)
    if selector is None:
        coverage = None
    if not parallel_fails and coverage is None:
        return None
    position = node_position(manager, vnode.raw, case.keyword_location)
    if position is None:
        return None
    return CaseWidthSite(position, module, parallel_fails, None if coverage is None else ItemCoverage(*coverage), selector)
