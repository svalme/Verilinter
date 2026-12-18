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


def condition_leaves_of(shape: ExprShape | None, depth: int = 0) -> list[Leaf]:
    """The condition leaf of every conditional in `shape`, in source order. They are not among `leaves_of`: they size nothing."""
    if shape is None or depth >= MAX_SHAPE_DEPTH:
        return []
    if isinstance(shape, UnaryShape):
        return condition_leaves_of(shape.operand, depth + 1)
    if isinstance(shape, BinaryShape):
        return condition_leaves_of(shape.left, depth + 1) + condition_leaves_of(shape.right, depth + 1)
    if isinstance(shape, ConditionalShape):
        own = [] if shape.condition is None else [shape.condition]
        return own + condition_leaves_of(shape.then, depth + 1) + condition_leaves_of(shape.otherwise, depth + 1)
    return []
