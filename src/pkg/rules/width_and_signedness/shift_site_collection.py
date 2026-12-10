"""Builds the width-check site of a shift expression from the walk.

The site holds the shapes of the shifted operand and of the amount, which need no scope; the widths and the constant
value of their leaves come from the elaborated design when the site is judged.
"""
from __future__ import annotations

from ...analysis.expressions.width_shape_builder import build_shape
from ...analysis.shifts.shift_sites import ShiftWidthSite
from ...parser.syntax import binary_operands, is_shift_expression
from ...source_keys.keys import ModuleKey, operator_anchor, source_position


def shift_width_site(vnode: object, manager: object, module: ModuleKey | None) -> ShiftWidthSite | None:
    """The site of `vnode` when it is a shift with both operands buildable, else None (also None when the construct has no
    position, because it was not written in a file)."""
    raw = vnode.raw
    if not is_shift_expression(raw):
        return None
    operands = binary_operands(raw)
    if operands is None:
        return None
    operand, amount = build_shape(operands[0], manager), build_shape(operands[1], manager)
    if operand is None or amount is None:
        return None
    anchor = operator_anchor(raw)
    position = source_position(manager, raw.sourceRange, anchor)
    if position is None:
        return None
    # text no macro wrote: the operator's own offset tells two shifts that start together apart
    offset = None if anchor is None or position.origin is not None else anchor.offset
    return ShiftWidthSite(position, module, operand, amount, offset)
