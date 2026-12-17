"""Which width records and judgments an analysis has to build: the ones an enabled rule declares it reads."""
from __future__ import annotations

from typing import Any

from ..vocabulary.findings.rule_selection import RuleSelection


def assignment_judgments_needed(
    selection: RuleSelection | None, node_runner: Any, symbol_runner: Any, module_runner: Any
) -> bool:
    """Whether a rule that the selection enables declares `needs_assignment_judgments` (`BaseDiagnostic`)."""
    return any(
        bool(getattr(rule, "needs_assignment_judgments", False))
        for runner in (node_runner, symbol_runner, module_runner)
        for rule in runner.rules_for(selection)
    )


def limits_report_requested(report_kind: str | None) -> bool:
    """Whether the run asked for the analysis limits report, which is written from the judgments of the whole set.

    A run that judges sites has the judgments already. A run that asks only for the report has no site to judge, but the set is
    still walked for it."""
    return report_kind == "limits"
