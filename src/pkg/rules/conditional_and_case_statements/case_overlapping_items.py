"""`CASE_OVERLAPPING_ITEMS` over the verdicts of Stage 2 (see `width_and_signedness/stage2_width_rule`)."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ...source_keys.keys import SourcePosition
from ..width_and_signedness.stage2_width_rule import Stage2WidthRule
from .case_items_stage2 import CaseItemsVerdict


class CaseOverlappingItemsRule(Stage2WidthRule):
    """Flags a case statement in which two items match a common value in some elaborated instance: the same value written two
    ways, a label that names a constant another label also gives, a wildcard of a `casez`, `casex` or `case ... inside` that
    covers another item, or two ranges that meet. An item with no value in the instance is not compared. The finding names the
    failing instances in `instances`."""

    code = "CASE_OVERLAPPING_ITEMS"
    message = "Case statement contains duplicate or overlapping case items"
    overlaps_with = ("NO_DUPLICATE_CASE_ITEM",)

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[CaseItemsVerdict, ...]]]:
        for outcome in judgments.case_items_outcomes:
            failing = outcome.overlaps
            if failing:
                yield outcome.site.position, failing
