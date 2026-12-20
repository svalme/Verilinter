"""The verdicts of a value transferred into a target: its width, its arithmetic capacity and its signedness.

An assignment, a port connection and the passing of an argument are transfers of a value into a target, and one rule of the language
(and one lint policy for capacity) judges them all. Each family keeps its own site and its own decision of when to ask; this module
holds the verdicts they share. It reads no syntax tree and no scope: the facts of one instance (`leaf_facts`) are all it knows.
"""
from __future__ import annotations

from collections.abc import Callable

from ...semantic.expr_type import ExprType, WidthDetermination
from ..expressions.width_shapes.constants import is_non_negative_constant
from ..expressions.width_shapes.evaluation import ShapeWidth
from ..expressions.width_shapes.model import CONTEXT_DETERMINED_OPS, BinaryShape, ConditionalShape, ExprShape, Leaf
from .leaf_facts import LeafFacts, constant_of
from .width_capacity import evaluate_capacity, evaluate_simple_width


def transfer_width_verdict(
    rhs: ExprShape | None, target_width: int, value: ShapeWidth, has_explicit_signedness_cast: bool = False
) -> tuple[int, int] | None:
    """`(target width, value width)` when a value is transferred into a target of another width, by an assignment or by the
    passing of an argument (both are assignment-like contexts). `rhs` is the shape the value is written as, or None for a value
    that is not an expression (the formal of an output argument). A value that grows with its context is sized at the target, so
    only an operand wider than the target differs; a value narrower than the target by an explicit signedness cast is intended."""
    if value.width is None:
        # no width, but a known floor (a conditional with an unsized arm) still loses the bits past the target
        floor = ExprType(lower_bound=value.lower_bound)
        return (target_width, value.lower_bound) if floor.exceeds(target_width) else None
    intentional_extension = value.width < target_width and has_explicit_signedness_cast
    determination = WidthDetermination.of(grows_with_context(rhs))
    if ExprType(value.width, value.signed, determination).differs_from(target_width) and not intentional_extension:
        return (target_width, value.width)
    return None


def capacity_verdict(shape: ExprShape | None, target_width: int, value_lower_bound: int, facts: LeafFacts) -> tuple[int, int] | None:
    """`(target width, capacity)` when the arithmetic capacity of `shape` exceeds the target and the width of the value
    transferred. A value that is no wider than its own capacity is an ordinary transfer, which the width rules judge.
    `value_lower_bound` is the floor of the value's width, used for a conditional with an unsized literal arm."""
    if shape is None:
        return None

    def widths(leaf: Leaf) -> tuple[int | None, bool] | None:
        fact = facts(leaf)
        return None if fact is None else (fact.width, fact.signed)

    constants = constant_of(facts)
    capacity = evaluate_capacity(shape, widths, constants)
    if capacity is None:
        capacity = evaluate_capacity(shape, widths, constants, floor=True)
    # the width of the value transferred, or the floor of it (a conditional with an unsized literal arm)
    transferred = evaluate_simple_width(shape, widths)
    if transferred is None and isinstance(shape, ConditionalShape):
        transferred = value_lower_bound
    if capacity is None or (transferred is not None and capacity <= transferred):
        return None
    return (target_width, capacity) if capacity > target_width else None


def grows_with_context(shape: ExprShape | None) -> bool:
    """True when the outermost operator is one whose result can outgrow its operands (`+`, `-`, `*`, a left shift)."""
    return isinstance(shape, BinaryShape) and shape.op in CONTEXT_DETERMINED_OPS


def transfer_signedness_verdict(
    target_signed: bool, value_signed: bool, rhs: ExprShape | None, constants: Callable[[Leaf], int | None]
) -> tuple[bool, bool] | None:
    """`(target signed, value signed)` when a value is transferred into a target of the other signedness. A signed value that
    is a non-negative constant reads the same in an unsigned target. `rhs` is None for a value that is not an expression."""
    if target_signed == value_signed:
        return None
    if value_signed and not target_signed and rhs is not None and is_non_negative_constant(rhs, constants):
        return None
    return (target_signed, value_signed)
