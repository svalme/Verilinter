"""`NO_DUPLICATE_CASE_ITEM` over the verdicts of Stage 2 (see `stage2/stage2_width_rule`)."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...source_keys.keys import SourcePosition
from ..stage2.stage2_width_rule import Stage2WidthRule
from .case_items_stage2 import CaseItemsVerdict


class NoDuplicateCaseItemRule(Stage2WidthRule):
    """Flags a case statement in which two items are the same value in some elaborated instance, however they are written
    (`2'b0` and `2'd0`, or two labels that name the same constant). Items that only overlap (a wildcard that covers another
    item, ranges that meet) are `CASE_OVERLAPPING_ITEMS`. An item with no value in the instance is not compared."""

    code = "NO_DUPLICATE_CASE_ITEM"
    message = "Duplicate case item detected"

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[CaseItemsVerdict, ...]]]:
        for outcome in judgments.outcomes_of(WidthSiteFamily.CASE_ITEMS):
            failing = outcome.duplicates
            if failing:
                yield outcome.site.position, failing
