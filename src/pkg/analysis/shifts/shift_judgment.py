"""The judgment of a shift site in one instance: is the constant amount outside the width of the shifted operand.

The shifted operand has the width of a plain operand (`evaluate_simple_width`: a name, a select, a concatenation, a cast, a
call, a sized literal, a shift of one of those); an unsized literal and a computed result have none, so they are not judged.
The amount is judged only when it is a compile-time constant in the instance. Nothing here reads a syntax tree or a scope.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..assignments.width_capacity import evaluate_simple_width
from ..assignments.width_judgment import LeafFacts
from ..expressions.width_shape_constants import shape_constant
from .shift_sites import ShiftWidthSite


@dataclass(frozen=True)
class ShiftJudgment:
    """The constant shift amount and the width of the shifted operand in one instance."""

    amount: int
    width: int

    @property
    def out_of_range(self) -> bool:
        return self.amount < 0 or self.amount >= self.width


def judge_shift(site: ShiftWidthSite, facts: LeafFacts) -> ShiftJudgment | None:
    """The judgment of `site` where `facts` answers for its leaves, or None when the instance gives the shifted operand no
    plain width or the amount no constant value."""

    def width_of(leaf):
        fact = facts(leaf)
        # a named constant whose type came from its own value has no width of its own
        return None if fact is None else (None if fact.from_value else fact.width, fact.signed)

    def constant_of(leaf):
        fact = facts(leaf)
        return None if fact is None else fact.constant

    amount = shape_constant(site.amount, constant_of)
    if amount is None:
        return None
    width = evaluate_simple_width(site.operand, width_of)
    return None if width is None else ShiftJudgment(amount, width)
