"""`FULL_PARALLEL_CASE_NOT_HELD` over the verdicts of Stage 2 (see `width_and_signedness/stage2_width_rule`)."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ...source_keys.keys import SourcePosition
from ...vocabulary.findings.profile import RuleProfile
from ..width_and_signedness.stage2_width_rule import Stage2WidthRule
from .case_stage2 import CaseVerdict


class FullParallelCaseNotHeldRule(Stage2WidthRule):
    """Flags a `full_case` or `parallel_case` pragma on a case statement that is provably not full or not parallel.
    The pragma is a tool directive (the standard has no such pragma): it tells a synthesis tool to treat the case as
    covering every value, or as having no overlap, whatever the simulation does. The language accepts the code, and a
    case whose constant items leave a selector value unmatched, or overlap, makes the pragma false, so synthesis and
    simulation can differ. A risk: the code shows the claim does not hold, not that a mismatch happens. The pragma
    itself is `NO_FULL_PARALLEL_CASE`.

    The overlap half needs no width and is reported once, with no instances. The coverage half is judged in each elaborated
    instance with the width the compiler gives the selector, and names the failing instances."""

    code = "FULL_PARALLEL_CASE_NOT_HELD"
    message = "full_case/parallel_case pragma on a case that is not full or not parallel"
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[CaseVerdict, ...]]]:
        for outcome in judgments.case_outcomes:
            if outcome.site.parallel_fails:
                yield outcome.site.position, ()  # the overlap holds in every instance, so no instance is named
            elif outcome.failing:
                yield outcome.site.position, outcome.failing
