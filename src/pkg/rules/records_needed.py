"""Which width records and judgments an analysis has to build: the ones an enabled rule declares it reads."""
from __future__ import annotations

from typing import Any

from ..elaboration.limit_diagnostics import ELABORATION_LIMIT_CODE
from ..elaboration.not_elaborated_diagnostics import MODULE_NOT_ELABORATED_CODE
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


def elaboration_limit_named(selection: RuleSelection | None) -> bool:
    """Whether the selection names the elaboration limit, which is reported from the walk of the elaborated design.

    A run that judges sites reports the limit from the combinations it builds. A selection that names only the limit has no
    site to judge, so the walk is made for it alone."""
    return selection is not None and bool(selection.enabled_codes) and ELABORATION_LIMIT_CODE in selection.enabled_codes


def module_not_elaborated_named(selection: RuleSelection | None) -> bool:
    """Whether the selection names the notice of a module with no elaborated instance, which is written from the judgments of the set.

    A selection that names only the notice judges no rule, but the sites are still collected and the set is walked for it."""
    return selection is not None and bool(selection.enabled_codes) and MODULE_NOT_ELABORATED_CODE in selection.enabled_codes
