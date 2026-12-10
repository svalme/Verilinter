"""Which width records an analysis has to build: the ones an enabled rule declares it reads."""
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


def records_needed(
    selection: RuleSelection | None,
    node_runner: Any,
    symbol_runner: Any,
    module_runner: Any,
    report_kind: str | None = None,
) -> tuple[bool, bool]:
    """`(file widths, connection widths)`: whether a rule that the selection enables declares `needs_file_widths`
    or `needs_connection_widths` (`BaseDiagnostic`).

    Both records are also built when the selection names the elaboration limit, which each of them reports (a module
    reaches the cap in the record of its file, or only in the whole set), and the whole-set record when the connection
    report is asked for, which reads the widths of every connection."""
    file_widths = False
    connection_widths = report_kind == "connections"
    for runner in (node_runner, symbol_runner, module_runner):
        for rule in runner.rules_for(selection):
            file_widths = file_widths or bool(getattr(rule, "needs_file_widths", False))
            connection_widths = connection_widths or bool(getattr(rule, "needs_connection_widths", False))
    if selection is not None and selection.enabled_codes and ELABORATION_LIMIT_CODE in selection.enabled_codes:
        file_widths = True
        connection_widths = True
    return file_widths, connection_widths
