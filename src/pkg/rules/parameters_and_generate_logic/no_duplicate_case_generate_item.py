"""`NO_DUPLICATE_CASE_GENERATE_ITEM` over the verdicts of Stage 2 (see `stage2/stage2_width_rule`)."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...source_keys.keys import SourcePosition
from ..conditional_and_case_statements.case_items_stage2 import CaseItemsVerdict
from ..stage2.stage2_width_rule import Stage2WidthRule


class NoDuplicateCaseGenerateItemRule(Stage2WidthRule):
    """Flags a generate `case` in which two items have the same value in some elaborated instance, however they are written
    (`2'b01` and `2'd1`, or two labels that name the same constant). The standard does not say which generate block is
    chosen when two items match the selector, and slang warns when the repeated value is the selector's. The rule reports the
    repeat whether or not the instance selects that value, since the next parameter value can. An item with no value in the
    instance is not compared. A case statement in a procedural block is `NO_DUPLICATE_CASE_ITEM`."""

    code = "NO_DUPLICATE_CASE_GENERATE_ITEM"
    message = "Two items of this generate case have the same value; the standard does not say which generate block is selected"

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[CaseItemsVerdict, ...]]]:
        for outcome in judgments.outcomes_of(WidthSiteFamily.CASE_GENERATE_ITEMS):
            failing = outcome.duplicates
            if failing:
                yield outcome.site.position, failing
