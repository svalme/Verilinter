"""An index narrower than the unpacked array it selects from needs, over the verdicts of Stage 2."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...source_keys.keys import SourcePosition
from ..stage2.stage2_width_rule import Stage2WidthRule
from .index_stage2 import IndexVerdict


class ArrayIndexWidthTooNarrowRule(Stage2WidthRule):
    """A bit-select index of an assignment (its target or its right side) that has fewer bits than the unpacked array
    dimension it selects from needs, in some elaborated instance. The elements the index cannot reach are never read or
    written through it."""

    code = "ARRAY_INDEX_WIDTH_TOO_NARROW"
    message = "Array index is narrower than the array dimension needs"

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[IndexVerdict, ...]]]:
        for outcome in judgments.outcomes_of(WidthSiteFamily.INDEX):
            failing = outcome.failing
            if failing:
                yield outcome.site.position, failing
