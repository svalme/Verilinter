"""Builds the site of a division or modulo from the walk."""
from __future__ import annotations

from ...analysis.expressions.width_shapes.builder import build_shape, leaf_for_range
from ...analysis.operators.div_mod_sites import DivModSite
from ...parser.syntax import binary_operands, is_divide_or_mod_expression
from ...source_keys.keys import ModuleKey, node_position, operator_anchor


def div_mod_site(vnode: object, manager: object, module: ModuleKey | None) -> DivModSite | None:
    """The site of `vnode` when it is a `/` or `%` whose divisor has a shape and which has a position, else None."""
    raw = vnode.raw
    if not is_divide_or_mod_expression(raw):
        return None
    operands = binary_operands(raw)
    divisor = None if operands is None else build_shape(operands[1], manager)
    text = None if operands is None else leaf_for_range(operands[1].sourceRange, False, manager)
    if divisor is None or text is None:
        return None
    anchor = operator_anchor(raw)
    position = node_position(manager, raw, anchor)
    if position is None:
        return None
    offset = None if anchor is None or position.origin is not None else anchor.offset
    return DivModSite(position, module, divisor, text, offset)
