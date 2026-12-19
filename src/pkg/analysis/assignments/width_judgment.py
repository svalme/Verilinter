"""Judges one assignment width site against the widths of one elaborated instance.

A site (`width_sites.AssignmentWidthSite`) records the shape of both sides of an assignment. This module takes the facts of one
instance (the width, signedness and constant of each leaf there) and says whether the assignment loses bits or changes
signedness. It reads no syntax tree and no scope, falls back on no estimate and no declared default: a leaf the instance has no
fact for makes the answer unknown, and the caller skips the site in that instance.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ...semantic.expr_type import ExprType, WidthDetermination
from ...semantic.models.assignment_record import AssignmentKind
from ...vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from ..expressions.site_guards import guard_blocks
from ..expressions.width_shape_constants import is_non_negative_constant, shape_constant, taken_arms
from ..expressions.width_shape_evaluation import ShapeWidth, evaluate_shape
from ..expressions.width_shapes import CONTEXT_DETERMINED_OPS, BinaryShape, ConditionalShape, ExprShape, Leaf
from .width_capacity import evaluate_capacity, evaluate_simple_width
from .wrap_judgment import judge_wrap
from .width_sites import AssignmentWidthSite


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


@dataclass(frozen=True)
class AssignmentJudgment:
    """The verdict of one site in one instance. `width` is `(target width, value width)` when the width rules report,
    with the value's lower bound as its width when its own width is unknown. `signedness` is `(target signed, value
    signed)` when the signedness rule reports. Neither set means the assignment is fine in this instance."""

    width: tuple[int, int] | None = None
    signedness: tuple[bool, bool] | None = None
    capacity: tuple[int, int] | None = None  # (target width, arithmetic capacity of the value) when the capacity exceeds both
    value_fits: bool = False  # the value is a constant in this instance and its bits all fit in the target: nothing is lost
    carries: bool = False  # a sum can be larger than the target holds, although the target is as wide as its operands
    borrows: bool = False  # a difference can be smaller than the target holds (below zero for an unsigned one)

    @property
    def truncates(self) -> bool:
        """True when the value is wider than the target and is not a constant that fits it: the lossy direction of a width mismatch."""
        return self.width is not None and self.width[1] > self.width[0] and not self.value_fits


def judge_assignment(site: AssignmentWidthSite, facts: LeafFacts) -> AssignmentJudgment | None:
    """The verdict of `site` in the instance behind `facts`, or None when a leaf of either side is unknown there. An instance
    that does not reach the site (a guard condition is a constant that keeps its arm from being taken) has no verdict to give."""
    if site.lhs is None or site.rhs is None:
        return None
    if guard_blocks(site.guards, constant_of(facts)):
        return AssignmentJudgment()  # a constant condition keeps the instance from reaching the assignment: nothing to judge there
    target = shape_width(site.lhs, facts)
    value = shape_width(site.rhs, facts)
    if target is None or target.width is None or value is None:
        return None
    # the width and the capacity are those of the arm each constant condition takes in this instance; the sign is the
    # language's, which a conditional takes from both of its arms
    constants = constant_of(facts)
    taken = taken_arms(site.rhs, constants)
    taken_value = value if taken is site.rhs else shape_width(taken, facts)
    if taken_value is None:
        return None
    return AssignmentJudgment(
        _width_verdict(site, taken, target, taken_value),
        _signedness_verdict(site, target, value, facts),
        _capacity_verdict(site, target, taken_value, facts, taken_arms(site.capacity_shape, constants) if site.capacity_shape is not None else None),
        _fits(shape_constant(taken, constants), target.width),
        *_wrap_verdict(site, target, facts, constants),
    )


def _wrap_verdict(site: AssignmentWidthSite, target: ShapeWidth, facts: LeafFacts, constants: Callable[[Leaf], int | None]) -> tuple[bool, bool]:
    """`(carries, borrows)` of the sums and differences of the value: see `wrap_judgment`. A compound `x += y` is the sum of
    the target and the right side."""
    if site.target_is_genvar:
        return False, False  # a genvar is a value of elaboration: it counts, and does not wrap
    shape = site.capacity_shape
    if site.kind is AssignmentKind.COMPOUND:
        if site.compound_op is None or site.lhs is None or site.rhs is None:
            return False, False
        shape = BinaryShape(site.compound_op, site.lhs, site.rhs)
    if shape is None:
        return False, False

    def widths(leaf: Leaf) -> tuple[int | None, bool] | None:
        fact = facts(leaf)
        return None if fact is None else (None if fact.from_value else fact.width, fact.signed)

    wrap = judge_wrap(taken_arms(shape, constants), target.width, widths, constants)
    return wrap.carries, wrap.borrows


def _fits(value: int | None, target_width: int) -> bool:
    """True when `value` is a constant that is not negative and needs no more bits than the target has."""
    return value is not None and 0 <= value < (1 << target_width)


def shape_width(shape: ExprShape, facts: LeafFacts) -> ShapeWidth | None:
    def leaf_width(leaf: Leaf) -> tuple[int | None, bool] | None:
        fact = facts(leaf)
        if fact is None:
            return None
        return (None if fact.from_value else fact.width, fact.signed)

    return evaluate_shape(shape, leaf_width)


def _width_verdict(site: AssignmentWidthSite, rhs: ExprShape, target: ShapeWidth, value: ShapeWidth) -> tuple[int, int] | None:
    target_width = target.width
    if site.kind is AssignmentKind.COMPOUND and value.width is not None:
        # `x op= y` is `x = x op y`: a narrower `y` is extended inside the operation and nothing is lost
        return (target_width, value.width) if value.width > target_width else None
    return transfer_width_verdict(rhs, target_width, value, site.has_explicit_signedness_cast)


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


def _capacity_verdict(
    site: AssignmentWidthSite, target: ShapeWidth, value: ShapeWidth, facts: LeafFacts, capacity_shape: ExprShape | None
) -> tuple[int, int] | None:
    if site.kind is AssignmentKind.COMPOUND:
        return None
    return capacity_verdict(capacity_shape, target.width, value.lower_bound, facts)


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


def _signedness_verdict(
    site: AssignmentWidthSite, target: ShapeWidth, value: ShapeWidth, facts: LeafFacts
) -> tuple[bool, bool] | None:
    if site.kind is AssignmentKind.COMPOUND or site.has_explicit_signedness_cast or site.is_sign_neutral:
        return None
    if site.lhs_is_concatenation:
        return None  # a concatenation takes no declared signedness
    return transfer_signedness_verdict(target.signed, value.signed, site.rhs, constant_of(facts))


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


def constant_of(facts: LeafFacts) -> Callable[[Leaf], int | None]:
    def constant(leaf: Leaf) -> int | None:
        fact = facts(leaf)
        return None if fact is None else fact.constant

    return constant
