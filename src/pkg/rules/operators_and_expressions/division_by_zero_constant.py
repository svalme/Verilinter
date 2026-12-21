"""A division or modulo whose divisor is the constant zero, over the verdicts of Stage 2."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...source_keys.keys import SourcePosition
from ...vocabulary.findings.claim import Claim
from ..stage2.stage2_width_rule import Stage2WidthRule
from .div_mod_stage2 import DivModVerdict


class DivisionByZeroConstantRule(Stage2WidthRule):
    """A `/` or `%` whose divisor is a compile-time constant equal to zero in some elaborated instance: a literal, a localparam,
    or a parameter an instance overrides to zero. A divisor that is not a constant in the instance is not judged, and a site
    no instance elaborates has no finding."""

    code = "DIVISION_BY_ZERO_CONSTANT"
    claim = Claim.RISK
    message = "Division or modulo by a constant zero divisor"

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[DivModVerdict, ...]]]:
        for outcome in judgments.outcomes_of(WidthSiteFamily.DIV_MOD):
            failing = outcome.failing
            if failing:
                yield outcome.site.position, failing
