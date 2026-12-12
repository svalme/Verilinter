"""The width of an indexed part select that the compiler rejects, over the verdicts of Stage 2."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ...source_keys.keys import SourcePosition
from ...vocabulary.findings.claim import Claim
from ..width_and_signedness.stage2_width_rule import Stage2WidthRule
from .part_select_width_stage2 import PartSelectWidthVerdict


class IndexedPartSelectWidthRule(Stage2WidthRule):
    """An indexed part select (`a[base +: w]`, `a[base -: w]`) whose width is not a positive constant integer in some
    elaborated instance: the compiler rejects it there. A width written with a parameter is judged on each instance, so an
    override that makes it zero is reported; a select that no instance elaborates is not."""

    code = "INDEXED_PART_SELECT_WIDTH"
    claim = Claim.DEFECT
    message = "Width of indexed part-select (+: / -:) must be a constant positive integer expression"

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[PartSelectWidthVerdict, ...]]]:
        for outcome in judgments.part_width_outcomes:
            failing = outcome.failing
            if failing:
                yield outcome.site.position, failing
