"""Which width records and judgments an analysis has to build: the ones an enabled rule declares it reads."""
from __future__ import annotations

from typing import Any

from ..elaboration.limit_diagnostics import ELABORATION_LIMIT_CODE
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


def connection_records_needed(
    selection: RuleSelection | None,
    node_runner: Any,
    symbol_runner: Any,
    module_runner: Any,
    report_kind: str | None = None,
) -> bool:
    """Whether a rule that the selection enables declares `needs_connection_widths` (`BaseDiagnostic`).

    The whole-set record is also built when the selection names the elaboration limit, which it reports, and when the
    connection report is asked for, which reads the widths of every connection. A run that judges sites reports the limit
    from the combinations it builds."""
    if report_kind == "connections":
        return True
    if selection is not None and selection.enabled_codes and ELABORATION_LIMIT_CODE in selection.enabled_codes:
        return True
    return any(
        bool(getattr(rule, "needs_connection_widths", False))
        for runner in (node_runner, symbol_runner, module_runner)
        for rule in runner.rules_for(selection)
    )
