"""A constant select outside the range of the vector it indexes, over the verdicts of Stage 2."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...source_keys.keys import SourcePosition
from ..stage2.stage2_width_rule import Stage2WidthRule
from .select_stage2 import SelectVerdict


class ConstantIndexOutOfRangeRule(Stage2WidthRule):
    """A bit-select, part-select or indexed part-select of a named vector whose constant index, bound or width falls outside
    the range of the packed dimension it indexes, in some elaborated instance. A part of a select that is not a constant in
    the instance is not judged, nor is a select of a parameter or localparam. For an indexed part select (`a[base +: W]`)
    only `W` is checked against the dimension's width: a constant `base` is not."""

    code = "CONSTANT_INDEX_OUT_OF_RANGE"
    message = "Constant bit-select or part-select index is out of the signal's declared range"

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[SelectVerdict, ...]]]:
        for outcome in judgments.outcomes_of(WidthSiteFamily.SELECT):
            failing = outcome.failing
            if failing:
                yield outcome.site.position, failing
