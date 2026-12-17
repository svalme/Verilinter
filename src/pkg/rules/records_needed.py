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
