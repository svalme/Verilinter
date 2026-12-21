"""The shift amount rule over the verdicts of Stage 2 (see `stage2_width_rule`)."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...source_keys.keys import SourcePosition
from .shift_stage2 import ShiftVerdict
from ..stage2.stage2_width_rule import Stage2WidthRule


class ShiftAmountOutOfRangeStage2Rule(Stage2WidthRule):
    """Flags a shift whose constant amount is negative or at least the width of the shifted operand in an elaborated
    instance. The shifted operand has a width when it is a name, a select, a concatenation, a cast, a call, a sized literal or a
    shift of one of those; an unsized literal and a computed result have none and are not judged."""

    code = "SHIFT_AMOUNT_OUT_OF_RANGE"
    message = "Constant shift amount is negative or exceeds the shifted operand's declared width"

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[ShiftVerdict, ...]]]:
        for outcome in judgments.outcomes_of(WidthSiteFamily.SHIFT):
            failing = outcome.failing
            if failing:
                yield outcome.site.position, failing
