"""`FULL_PARALLEL_CASE_NOT_HELD` over the verdicts of Stage 2 (see `stage2/stage2_width_rule`)."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...source_keys.keys import SourcePosition
from ...vocabulary.findings.profile import RuleProfile
from ..stage2.stage2_width_rule import Stage2WidthRule
from .case_items_stage2 import CaseItemsVerdict


class FullParallelCaseNotHeldRule(Stage2WidthRule):
    """Flags a `full_case` or `parallel_case` pragma on a case statement that is provably not full or not parallel in some
    elaborated instance. The pragma is a tool directive (the standard has no such pragma): it tells a synthesis tool to treat
    the case as covering every value, or as having no overlap, whatever the simulation does. The language accepts the code,
    and a case whose items leave a selector value unmatched, or overlap, makes the pragma false, so synthesis and simulation
    can differ. A risk: the code shows the claim does not hold, not that a mismatch happens. The pragma itself is
    `NO_FULL_PARALLEL_CASE`.

    Both halves are judged in each instance, with the value the compiler gives each label and the width it gives the selector,
    and the finding names the failing instances. An item that reads a runtime signal has no value, so a case with such an item
    is not judged for coverage."""

    code = "FULL_PARALLEL_CASE_NOT_HELD"
    message = "full_case/parallel_case pragma on a case that is not full or not parallel"
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)

    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[CaseItemsVerdict, ...]]]:
        for outcome in judgments.outcomes_of(WidthSiteFamily.CASE_ITEMS):
            failing: list[CaseItemsVerdict] = []
            if outcome.site.parallel_case:
                failing.extend(outcome.overlaps)
            if outcome.site.full_case:
                failing.extend(verdict for verdict in outcome.not_full if verdict not in failing)
            if failing:
                yield outcome.site.position, tuple(failing)
