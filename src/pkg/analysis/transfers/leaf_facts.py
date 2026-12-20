"""What one elaborated instance says of one leaf of an expression shape.

`LeafFact` is the width, signedness and compile-time value of a leaf in one instance; `LeafFacts` answers it. Every judgment of an
instance reads its leaves through these facts: a leaf the instance has no fact for makes the answer unknown, and the caller skips
the site in that instance. This module reads no syntax tree and no scope.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ...vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from ..expressions.width_shapes.evaluation import ShapeWidth, evaluate_shape
from ..expressions.width_shapes.model import ExprShape, Leaf


@dataclass(frozen=True)
class LeafFact:
    """What one instance says of one leaf: its width, its signedness and its compile-time value when it has one. A leaf
    whose type came from its own value has a width in the instance, but nobody declared it: it is judged as an unsized
    literal is, one with no width of its own."""

    width: int
    signed: bool
    constant: int | None = None
    from_value: bool = False  # the type of a named constant came from its own value: an override changes it
    missing: ConstantUnknownReason | None = None  # why `constant` is None; the case item judgment reads it for `UNFOLDABLE`
    ranges: tuple[tuple[int, int], ...] = ()  # the packed dimensions of a named vector, outermost first, as (left, right)


LeafFacts = Callable[[Leaf], LeafFact | None]
"""Answers the fact of a leaf in one instance, or None when the instance has none (the leaf is unresolved there)."""


def shape_width(shape: ExprShape, facts: LeafFacts) -> ShapeWidth | None:
    def leaf_width(leaf: Leaf) -> tuple[int | None, bool] | None:
        fact = facts(leaf)
        if fact is None:
            return None
        return (None if fact.from_value else fact.width, fact.signed)

    return evaluate_shape(shape, leaf_width)


def constant_of(facts: LeafFacts) -> Callable[[Leaf], int | None]:
    def constant(leaf: Leaf) -> int | None:
        fact = facts(leaf)
        return None if fact is None else fact.constant

    return constant
