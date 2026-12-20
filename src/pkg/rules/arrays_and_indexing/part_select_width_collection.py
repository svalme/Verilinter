"""Builds the width site of an indexed part select from the walk."""
from __future__ import annotations

from ...analysis.expressions.width_shapes.builder import leaf_for_range
from ...analysis.indexing.part_select_width_sites import PartSelectWidthSite
from ...parser.syntax import indexed_part_select_width_expression
from ...source_keys.keys import ModuleKey, node_position


def part_select_width_site(vnode: object, manager: object, module: ModuleKey | None) -> PartSelectWidthSite | None:
    """The site of `vnode` when it is an indexed part select with a width and a position, else None."""
    width = indexed_part_select_width_expression(vnode.raw)
    if width is None:
        return None
    leaf = leaf_for_range(width.sourceRange, False, manager)
    position = node_position(manager, vnode.raw)
    return None if leaf is None or position is None else PartSelectWidthSite(position, module, leaf)
