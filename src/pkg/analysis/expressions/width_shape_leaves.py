"""The leaves of a shape, left to right."""
from __future__ import annotations

from .width_shapes import MAX_SHAPE_DEPTH, BinaryShape, ConditionalShape, ExprShape, Leaf, UnaryShape


def leaves_of(shape: ExprShape | None, depth: int = 0) -> list[Leaf]:
    """Every leaf of `shape` in source order; a shape nested past the depth limit has none beyond it."""
    if shape is None or depth >= MAX_SHAPE_DEPTH:
        return []
    if isinstance(shape, Leaf):
        return [shape]
    if isinstance(shape, UnaryShape):
        return leaves_of(shape.operand, depth + 1)
    if isinstance(shape, BinaryShape):
        return leaves_of(shape.left, depth + 1) + leaves_of(shape.right, depth + 1)
    if isinstance(shape, ConditionalShape):
        return leaves_of(shape.then, depth + 1) + leaves_of(shape.otherwise, depth + 1)
    return []
