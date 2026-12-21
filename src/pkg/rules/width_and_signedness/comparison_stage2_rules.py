"""The comparison width rules over the verdicts of Stage 2 (see `stage2_width_rule`)."""
from __future__ import annotations

from abc import abstractmethod
from collections.abc import Iterable
from typing import Any

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...source_keys.keys import SourcePosition
from ...vocabulary.findings.confidence import Confidence
from .comparison_stage2 import ComparisonRule, ComparisonVerdict
from ..stage2.stage2_width_rule import Stage2WidthRule


class _ComparisonStage2Rule(Stage2WidthRule):
    @property
    @abstractmethod
    def rule(self) -> ComparisonRule: ...

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[ComparisonVerdict, ...]]]:
        for outcome in judgments.outcomes_of(WidthSiteFamily.COMPARISON):
            failing = outcome.failing(self.rule)
            if failing:
                yield outcome.site.position, failing


class ComparisonWidthMismatchStage2Rule(_ComparisonStage2Rule):
    """Flags a comparison whose operands have different widths in an elaborated instance, or whose literal operand is outside
    the range of the other operand. The width of an operand is the one the compiler gives it in the instance."""

    code = "COMPARISON_WIDTH_MISMATCH"
    rule = ComparisonRule.WIDTH_MISMATCH
    message = "Comparison operands have mismatched bit widths"


class ComparisonSignednessMismatchStage2Rule(_ComparisonStage2Rule):
    """Flags a comparison of a signed and an unsigned operand where the mix changes the result: any relational comparison,
    and an equality comparison of operands of different widths."""

    code = "COMPARISON_SIGNEDNESS_MISMATCH"
    rule = ComparisonRule.SIGNEDNESS_MISMATCH
    message = "Comparison mixes signed and unsigned operands"
    confidence = Confidence.HEURISTIC


class ComparisonAlwaysConstantStage2Rule(_ComparisonStage2Rule):
    """Flags a comparison of an operand with the limit of its range, which has one outcome for every value."""

    code = "COMPARISON_ALWAYS_CONSTANT"
    rule = ComparisonRule.ALWAYS_CONSTANT
    message = "Comparison of an operand against the limit of its range always has the same result"
    confidence = Confidence.HEURISTIC
