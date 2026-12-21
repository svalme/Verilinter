"""Judges one call argument against the formal it is passed to in one elaborated instance.

Passing a value to a subroutine input, output or inout argument is an assignment-like context: an input is assigned from the
actual argument on the call, an output is assigned to the actual argument on the return, and an inout is assigned both ways.
The two sides are sized and signed as the sides of an assignment are, so this module reads the same transfer verdicts the
assignment judgment does (`transfer_width_verdict`, `transfer_signedness_verdict`) and adds only which side is the target.

A site (`call_argument_sites.CallArgumentSite`) keeps the shape of the actual argument. The facts of the formal come from the
elaborated design (`FormalFacts`) and those of the actual's leaves from `LeafFacts`. Nothing here reads a syntax tree or a scope,
and nothing falls back on an estimate: an actual with a leaf the instance has no fact for gives no verdict. A `ref` argument
is not judged (the language requires equivalent types there, and the compiler rejects a mismatch), nor is a formal that is
not an integral vector.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...vocabulary.symbols.port_direction import PortDirection
from ..transfers.leaf_facts import LeafFacts, constant_of, shape_width
from ..transfers.transfer_verdicts import capacity_verdict, transfer_signedness_verdict, transfer_width_verdict
from ..expressions.site_guards import guard_blocks
from ..expressions.width_shapes.constants import shape_constant, taken_arms
from ..expressions.width_shapes.evaluation import ShapeWidth
from .call_argument_sites import CallArgumentSite


@dataclass(frozen=True)
class FormalFacts:
    """The formal argument as one instance has it. `width` and `signed` are None for a formal that is not an integral vector."""

    direction: PortDirection
    width: int | None
    signed: bool | None
    is_integral: bool = True


@dataclass(frozen=True)
class CallArgumentJudgment:
    """The verdict of one argument in one instance.

    `width` is `(formal width, actual width)` and `signedness` is `(formal signed, actual signed)`, whichever way the value
    goes. `truncates` is set when bits are lost where the value is passed: an input whose actual is wider than the formal (and is
    not a constant that fits it), an output whose formal is wider than the actual, and an inout whose widths differ, because one
    of its two copies narrows. `capacity` is `(formal width, arithmetic capacity of the argument)` for an expression passed to an
    input, which is sized at the formal, so a sum or a product can fill more bits than the formal holds although no operand is wider.
    All four empty: the argument is fine in this instance, or it is one the rules do not judge."""

    width: tuple[int, int] | None = None
    signedness: tuple[bool, bool] | None = None
    truncates: bool = False
    capacity: tuple[int, int] | None = None


def judge_call_argument(site: CallArgumentSite, formal: FormalFacts, facts: LeafFacts) -> CallArgumentJudgment | None:
    """The verdict of `site` for `formal` in the instance behind `facts`, or None when nothing can be judged there (a leaf of
    the actual has no width, or the formal has none)."""
    if formal.direction is PortDirection.REF or not formal.is_integral or formal.width is None or formal.signed is None or site.expr is None:
        return None
    constants = constant_of(facts)
    if guard_blocks(site.guards, constants):
        return CallArgumentJudgment()  # a constant condition keeps the instance from reaching the call: nothing to judge there
    actual = shape_width(site.expr, facts)
    if actual is None:
        return None
    # the width is that of the arm each constant condition takes in this instance; the sign is the language's
    taken = taken_arms(site.expr, constants)
    taken_actual = actual if taken is site.expr else shape_width(taken, facts)
    if taken_actual is None:
        return None
    formal_side = ShapeWidth(formal.width, formal.signed)
    into_formal = formal.direction in (PortDirection.INPUT, PortDirection.INOUT)
    out_of_formal = formal.direction in (PortDirection.OUTPUT, PortDirection.INOUT)
    width = None
    truncates = False
    signedness = None
    capacity = None
    if into_formal:
        width = transfer_width_verdict(taken, formal.width, taken_actual, site.has_explicit_signedness_cast)
        fits = _fits(shape_constant(taken, constants), formal.width)
        truncates = width is not None and width[1] > width[0] and not fits
        if formal.direction is PortDirection.INPUT:
            capacity = capacity_verdict(site.capacity_shape, formal.width, taken_actual.lower_bound, facts)
        if not (site.has_explicit_signedness_cast or site.is_sign_neutral):
            signedness = transfer_signedness_verdict(formal.signed, actual.signed, site.expr, constants)
    if out_of_formal and taken_actual.width is not None:
        returned = transfer_width_verdict(None, taken_actual.width, formal_side)
        if returned is not None:
            width = width or (returned[1], returned[0])
            truncates = truncates or returned[1] > returned[0]
        if signedness is None and not site.is_concatenation:
            back = transfer_signedness_verdict(actual.signed, formal.signed, None, constants)
            signedness = None if back is None else (back[1], back[0])
    return CallArgumentJudgment(width, signedness, truncates, capacity)


def _fits(value: int | None, target_width: int) -> bool:
    """True when `value` is a constant that is not negative and needs no more bits than the target has."""
    return value is not None and 0 <= value < (1 << target_width)
