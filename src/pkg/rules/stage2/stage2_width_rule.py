"""The width rules over the verdicts of Stage 2: one finding for each site that fails in some instance.

A finding names the instances where the site fails in `instances` (a combination of parameter values with the instance
paths that use it), so the message stays what the rule says. A site that no instance elaborates has no finding. A site
that cannot be judged in an instance (a leaf has no width there) gives no finding for that instance.
"""
from __future__ import annotations

from abc import abstractmethod
from collections.abc import Iterable
from typing import Any

from ...semantic.scope import UndeclaredRecordRead
from ...semantic.symbol_table import SymbolTable
from ...source_keys.keys import SourcePosition
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ..base_symbol_rule import BaseSymbolRule


def _instance_entry(verdict: Any) -> dict[str, Any]:
    return {"parameters": {name: value for name, value in verdict.params}, "instances": list(verdict.instances)}


class Stage2WidthRule(BaseSymbolRule):
    """A rule that reports each site some instance fails. A subclass says which sites fail and where: `failures`."""

    needs_assignment_judgments = True
    claim = Claim.RISK
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    @abstractmethod
    def failures(self, judgments: Any) -> Iterable[tuple[SourcePosition, tuple[Any, ...]]]:
        """The position of each site that fails in some instance, with the verdicts in which it fails."""

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        judgments = symbol_table.stage2.assignments
        if judgments is None:
            if symbol_table.stage2.assignments_skipped:
                raise UndeclaredRecordRead(
                    "a rule read the assignment judgments, but no enabled rule declares `needs_assignment_judgments = True`"
                )
            return []
        found: dict[tuple[str, int, int], dict[str, Any]] = {}
        for position, failing in self.failures(judgments):
            diagnostic = self._finding(position, judgments.finding_file_of(position.path))
            body = diagnostic.get("expansion", {})
            where = (
                diagnostic["file"],
                diagnostic["line"],
                diagnostic["col"],
                body.get("file", ""),
                body.get("line", 0),
                body.get("col", 0),
            )
            merged = found.setdefault(where, diagnostic)
            entries = [_instance_entry(verdict) for verdict in failing]
            merged["instances"].extend(entry for entry in entries if entry not in merged["instances"])
        return list(found.values())

    def _finding(self, position: SourcePosition, file: str) -> dict[str, Any]:
        location: dict[str, Any] = {"file": file, "line": position.line, "col": position.column}
        if position.expansion is not None:
            macro, body_file, body_line, body_col = position.expansion
            location["expansion"] = {"macro": macro, "file": body_file, "line": body_line, "col": body_col}
        diagnostic = self.report_at(location)
        diagnostic["instances"] = []
        return diagnostic
