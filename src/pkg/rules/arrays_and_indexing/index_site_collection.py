"""Builds the index-width site of an assignment from the walk.

The site holds, for each bit select of an unpacked array on the assignment's target or in its right side, the array's
declarator place, the dimension the select indexes and the shape of the index, which need no scope; the size of the array and the
width of the index come from the elaborated design when the site is judged.
"""
from __future__ import annotations

from ...analysis.expressions.width_shape_builder import build_shape
from ...analysis.indexing.index_sites import IndexSelect, IndexWidthSite
from ...parser.syntax import SelectShape, element_select_index_or_range, extract_assignment_target_and_selectors
from ...parser.traversal.visited_once import VisitedOnce
from ...parser.types import SyntaxNode
from ...semantic.models.assignment_record import AssignmentKind, AssignmentRecord
from ...source_keys.keys import ModuleKey, assignment_anchor, normal_path, source_position
from ..name_lookup import named_symbol


def index_width_site(record: AssignmentRecord, ctx: object, manager: object, module: ModuleKey | None) -> IndexWidthSite | None:
    """The site of `record` when it is a plain assignment with at least one index select of an unpacked array whose index has a
    shape, else None (also None when the construct has no position, because it was not written in a file)."""
    if record.kind == AssignmentKind.COMPOUND or record.rhs is None:
        return None  # the right side of a compound assignment is not the value transferred
    target = record.combined_target()
    scope = getattr(ctx, "scope", lambda: None)()
    if target is None or scope is None:
        return None
    selects = [*_target_selects(target, manager), *_right_selects(record.rhs, scope, manager)]
    if not selects:
        return None
    position = source_position(manager, record.node.sourceRange, assignment_anchor(record.node))
    return None if position is None else IndexWidthSite(position, module, tuple(selects))


def _selects_of(selectors: list[object], symbol: object, manager: object) -> list[IndexSelect]:
    """The bit selects among `selectors` of an unpacked array `symbol` that has a place and an index with a shape."""
    declarations = getattr(symbol, "declarations", None)
    if not selectors or not declarations or not getattr(symbol, "unpacked_dimensions", None):
        return []
    location = declarations[0]
    if not location or "file" not in location:
        return []
    array = (normal_path(location["file"]), int(location.get("line", 0)), int(location.get("col", 0)))
    names_parameter = any(not _is_integer(text) for pair in symbol.unpacked_dimensions for text in pair)
    found = []
    for dimension, selector in enumerate(selectors):
        unwrapped = element_select_index_or_range(selector)
        if unwrapped is None or unwrapped[0] is not SelectShape.BIT:
            continue
        index = build_shape(unwrapped[1], manager)
        if index is not None:
            found.append(IndexSelect(array, dimension, index, names_parameter))
    return found


def _is_integer(text: object) -> bool:
    try:
        int(text)
    except (ValueError, TypeError):
        return False
    return True


def _target_selects(target: object, manager: object) -> list[IndexSelect]:
    found: list[IndexSelect] = []
    pending = [target]
    seen = VisitedOnce()
    while pending:
        current = pending.pop()
        if not seen.first_time(current):
            continue
        if getattr(current, "is_concatenated", False):
            pending.extend(reversed(list(getattr(current, "elements", []))))
            continue
        selectors = getattr(current, "selectors", None)
        symbol = getattr(current, "base_symbol", None)
        if selectors and symbol:
            found.extend(_selects_of(selectors, symbol, manager))
    return found


def _right_selects(node: object, scope: object, manager: object) -> list[IndexSelect]:
    """The selects in `node` or below it, in source order."""
    found: list[IndexSelect] = []
    pending = [node]
    seen = VisitedOnce()
    while pending:
        current = pending.pop()
        if current is None or not seen.first_time(current):
            continue
        name, selectors = extract_assignment_target_and_selectors(current)
        if name and selectors:
            symbol = named_symbol(scope, name)
            if symbol is not None:
                found.extend(_selects_of(selectors, symbol, manager))
        if isinstance(current, SyntaxNode):
            pending.extend(reversed([child for child in current if isinstance(child, SyntaxNode)]))
    return found
