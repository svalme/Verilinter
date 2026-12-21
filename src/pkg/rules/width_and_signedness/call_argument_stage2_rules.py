"""The call argument width rules over the verdicts of Stage 2 (see `stage2_width_rule`).

Passing a value to a subroutine input, output or inout argument is an assignment-like context, so the language accepts it at any
width and sign: an input is assigned from the actual on the call, an output to the actual on the return, an inout both ways.
A finding sits at the argument (the expression of an ordered argument, the argument of a named one). The three rules share one
judgment and one site, and report different things: the width differing, the bits lost, the sign differing.
"""
from __future__ import annotations

from abc import abstractmethod
from collections.abc import Iterable
from typing import Any

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...source_keys.keys import SourcePosition
from .call_argument_stage2 import CallArgumentRule, CallArgumentVerdict
from ..stage2.stage2_width_rule import Stage2WidthRule


class _CallArgumentStage2Rule(Stage2WidthRule):
    @property
    @abstractmethod
    def rule(self) -> CallArgumentRule: ...

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[CallArgumentVerdict, ...]]]:
        for outcome in judgments.outcomes_of(WidthSiteFamily.CALL_ARGUMENT):
            failing = outcome.failing(self.rule)
            if failing:
                yield outcome.site.position, failing


class CallArgumentWidthMismatchStage2Rule(_CallArgumentStage2Rule):
    """Flags an argument of a function or task call whose width differs from its formal's in an elaborated instance.

    An input is judged as the actual assigned to the formal, an output as the formal assigned to the actual, an inout both ways.
    An expression that grows with its context (a sum, a conditional or a bitwise expression passed to an input) is sized at the
    formal, so only an operand wider than the formal differs."""

    code = "CALL_ARGUMENT_WIDTH_MISMATCH"
    rule = CallArgumentRule.WIDTH_MISMATCH
    message = "Call argument width does not match the formal argument's width"


class CallArgumentTruncationStage2Rule(_CallArgumentStage2Rule):
    """The lossy direction of `CALL_ARGUMENT_WIDTH_MISMATCH`: it co-fires with it on the same argument in the same instances.

    Bits are lost where an input's actual is wider than the formal (and is not a constant that fits), where an output's formal is
    wider than the actual it is returned to, and for an inout whose widths differ, because one of its two copies narrows."""

    code = "CALL_ARGUMENT_TRUNCATION"
    rule = CallArgumentRule.TRUNCATION
    message = "Call argument is passed between widths that lose bits, causing implicit truncation"
    overlaps_with = ("CALL_ARGUMENT_WIDTH_MISMATCH",)


class CallArgumentArithmeticTruncationStage2Rule(_CallArgumentStage2Rule):
    """Flags an input argument whose sum or product can fill more bits than the formal holds, in an elaborated instance.

    The argument is sized at the formal, so `CALL_ARGUMENT_WIDTH_MISMATCH` sees no difference for `f(a * b)` with 4-bit operands
    and a 4-bit formal, but the upper bits of the product are lost (the same capacity policy as `ARITHMETIC_RESULT_TRUNCATION`,
    with the formal as the target). A signedness cast around the arithmetic leaves its bits as they are; a size cast is a boundary.
    Only an input is judged: an output or inout actual is a variable, not an expression."""

    code = "CALL_ARGUMENT_ARITHMETIC_TRUNCATION"
    rule = CallArgumentRule.ARITHMETIC_TRUNCATION
    message = "Arithmetic result of a call argument is wider than its formal, causing implicit truncation"


class CallArgumentSignednessMismatchStage2Rule(_CallArgumentStage2Rule):
    """Flags an argument of a function or task call whose signedness differs from its formal's in an elaborated instance.

    The same signedness policy as `ASSIGNMENT_SIGNEDNESS_MISMATCH`: an explicit signedness cast, a sign-neutral expression, a
    signed constant that is not negative and an output returned to a concatenation are not reported."""

    code = "CALL_ARGUMENT_SIGNEDNESS_MISMATCH"
    rule = CallArgumentRule.SIGNEDNESS_MISMATCH
    message = "Call argument signedness does not match the formal argument's signedness"
