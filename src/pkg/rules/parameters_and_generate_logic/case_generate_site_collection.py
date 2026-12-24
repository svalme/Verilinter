"""Builds the items site of a generate `case` from the walk: each item as a literal pattern or the shape of a constant expression."""
from __future__ import annotations

from ...analysis.case_coverage.case_items import CaseItem, CaseItemsSite
from ...analysis.case_coverage.item_builder import case_item_of
from ...parser.syntax import case_generate_keyword_token, case_item_expressions, case_statement_items, is_case_generate_node
from ...source_keys.keys import ModuleKey, node_position
from ...vocabulary.expressions.case_style import CaseStyle


def case_generate_items_site(vnode: object, manager: object, module: ModuleKey | None) -> CaseItemsSite | None:
    """The site of `vnode` when it is a generate `case` with two or more items to compare, else None. An item the walk cannot
    read as a literal or a constant expression is left out; a `default` item has no value to compare."""
    raw = vnode.raw
    if not is_case_generate_node(raw):
        return None
    items: list[CaseItem] = []
    for item in case_statement_items(raw):
        for expression in case_item_expressions(item):
            built = case_item_of(expression, CaseStyle.CASE, manager)
            if built is not None:
                items.append(built)
    keyword = case_generate_keyword_token(raw)
    position = node_position(manager, raw, None if keyword is None else keyword.location)
    if len(items) < 2 or position is None:
        return None
    return CaseItemsSite(position, module, CaseStyle.CASE, tuple(items), generate=True)
