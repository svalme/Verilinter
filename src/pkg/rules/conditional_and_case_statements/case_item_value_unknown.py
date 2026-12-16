"""`CASE_ITEM_VALUE_UNKNOWN` over the verdicts of Stage 2 (see `width_and_signedness/stage2_width_rule`)."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ...source_keys.keys import SourcePosition
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.confidence import Confidence
from ..width_and_signedness.stage2_width_rule import Stage2WidthRule
from .case_items_stage2 import CaseItemsVerdict


class CaseItemValueUnknownRule(Stage2WidthRule):
    """Flags a case statement with an item that names a constant the compiler could not reduce to an integer in some elaborated
    instance (a parameter written with wildcard digits is the case in point), so the duplicate, overlap and coverage rules did
    not compare that item.

    The finding says something about the tool and nothing about the code: the label is legal (a `casez` or `casex` label may
    carry wildcard bits whatever way it is written). One finding for each case statement, at the statement, with the instances
    where it applies; the items are not listed one by one. An item that reads a runtime signal is a condition and is not
    reported, and neither is an item in a branch no instance elaborates."""

    code = "CASE_ITEM_VALUE_UNKNOWN"
    message = "Cannot establish the value of a case item, so it was not compared with the other items"
    claim = Claim.ANALYSIS_LIMIT
    category = RuleCategory.ANALYSIS_LIMITS
    confidence = Confidence.ANALYSIS_LIMIT

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[CaseItemsVerdict, ...]]]:
        for outcome in judgments.case_items_outcomes:
            failing = outcome.unknown_values
            if failing:
                yield outcome.site.position, failing
