"""The assignment width rules over the verdicts of Stage 2 (see `stage2_width_rule`)."""
from __future__ import annotations

from abc import abstractmethod
from collections.abc import Iterable
from typing import Any

from ...source_keys.keys import SourcePosition
from .assignment_stage2 import AssignmentRule, InstanceVerdict
from .stage2_width_rule import Stage2WidthRule


class _AssignmentStage2Rule(Stage2WidthRule):
    @property
    @abstractmethod
    def rule(self) -> AssignmentRule: ...

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[InstanceVerdict, ...]]]:
        for outcome in judgments.outcomes:
            failing = outcome.failing(self.rule)
            if failing:
                yield outcome.site.position, failing


class AssignmentWidthMismatchStage2Rule(_AssignmentStage2Rule):
    code = "ASSIGNMENT_WIDTH_MISMATCH"
    rule = AssignmentRule.WIDTH_MISMATCH
    message = "Assignment right-hand side width does not match its target's declared width"


class AssignmentSignednessMismatchStage2Rule(_AssignmentStage2Rule):
    code = "ASSIGNMENT_SIGNEDNESS_MISMATCH"
    rule = AssignmentRule.SIGNEDNESS_MISMATCH
    message = "Assignment right-hand side signedness does not match its target's declared signedness"


class ArithmeticResultTruncationStage2Rule(_AssignmentStage2Rule):
    """Flags a target narrower than the arithmetic capacity of its right side in an elaborated instance.

    Full-product capacity is a lint policy, distinct from language expression sizing: a sum counts its widest operand, a
    product the sum of the operand widths, a conditional its widest branch, a named constant the bits of its value. Casts
    that change only the signedness leave the capacity of their argument; any other cast is a boundary. Addition carry-out is
    outside this policy. A right side that is a plain operand (a name, a select, a concatenation) is an ordinary transfer,
    judged by the width rules."""

    code = "ARITHMETIC_RESULT_TRUNCATION"
    rule = AssignmentRule.ARITHMETIC_TRUNCATION
    message = "Arithmetic result is wider than its assignment target, causing implicit truncation"


class AssignmentTruncationStage2Rule(_AssignmentStage2Rule):
    """The lossy direction of `ASSIGNMENT_WIDTH_MISMATCH`: it co-fires with it on the same site in the same instances."""

    code = "ASSIGNMENT_TRUNCATION"
    rule = AssignmentRule.TRUNCATION
    message = "Assignment right-hand side is wider than its target, causing implicit truncation"
    overlaps_with = ("ASSIGNMENT_WIDTH_MISMATCH",)
