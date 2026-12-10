"""The assignment width rules over the verdicts of Stage 2: one finding for each site that fails in some instance.

A finding names the instances where the site fails in `instances` (a combination of parameter values with the instance
paths that use it), so the message stays what the rule says. A site that no instance elaborates has no finding. A site
that cannot be judged in an instance (a leaf has no width there) gives no finding for that instance.
"""
from __future__ import annotations

from abc import abstractmethod
from typing import Any

from ...semantic.scope import UndeclaredRecordRead
from ...semantic.symbol_table import SymbolTable
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ..base_symbol_rule import BaseSymbolRule
from .assignment_stage2 import AssignmentRule, InstanceVerdict, SiteOutcome


def _instance_entry(verdict: InstanceVerdict) -> dict[str, Any]:
    return {"parameters": {name: value for name, value in verdict.params}, "instances": list(verdict.instances)}


class _AssignmentStage2Rule(BaseSymbolRule):
    @property
    @abstractmethod
    def rule(self) -> AssignmentRule: ...

    needs_assignment_judgments = True
    claim = Claim.RISK
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        judgments = symbol_table.stage2.assignments
        if judgments is None:
            if symbol_table.stage2.assignments_skipped:
                raise UndeclaredRecordRead(
                    "a rule read the assignment judgments, but no enabled rule declares `needs_assignment_judgments = True`"
                )
            return []
        found: dict[tuple[str, int, int], dict[str, Any]] = {}
        for outcome in judgments.outcomes:
            failing = outcome.failing(self.rule)
            if not failing:
                continue
            diagnostic = self._finding(outcome, judgments.file_of(outcome.site.position.path))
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

    def _finding(self, outcome: SiteOutcome, file: str) -> dict[str, Any]:
        position = outcome.site.position
        location: dict[str, Any] = {"file": file, "line": position.line, "col": position.column}
        if position.expansion is not None:
            macro, body_file, body_line, body_col = position.expansion
            location["expansion"] = {"macro": macro, "file": body_file, "line": body_line, "col": body_col}
        diagnostic = self.report_at(location)
        diagnostic["instances"] = []
        return diagnostic


class AssignmentWidthMismatchStage2Rule(_AssignmentStage2Rule):
    code = "ASSIGNMENT_WIDTH_MISMATCH"
    rule = AssignmentRule.WIDTH_MISMATCH
    message = "Assignment right-hand side width does not match its target's declared width"


class AssignmentSignednessMismatchStage2Rule(_AssignmentStage2Rule):
    code = "ASSIGNMENT_SIGNEDNESS_MISMATCH"
    rule = AssignmentRule.SIGNEDNESS_MISMATCH
    message = "Assignment right-hand side signedness does not match its target's declared signedness"


class ArithmeticResultTruncationStage2Rule(_AssignmentStage2Rule):
    """Flags a target narrower than the arithmetic capacity of its right side in an elaborated instance.

    Full-product capacity is a lint policy, distinct from language expression sizing: a sum counts its widest operand, a
    product the sum of the operand widths, a conditional its widest branch, a named constant the bits of its value. Casts
    that change only the signedness leave the capacity of their argument; any other cast is a boundary. Addition carry-out is
    outside this policy. A right side that is a plain operand (a name, a select, a concatenation) is an ordinary transfer,
    judged by the width rules."""

    code = "ARITHMETIC_RESULT_TRUNCATION"
    rule = AssignmentRule.ARITHMETIC_TRUNCATION
    message = "Arithmetic result is wider than its assignment target, causing implicit truncation"


class AssignmentTruncationStage2Rule(_AssignmentStage2Rule):
    """The lossy direction of `ASSIGNMENT_WIDTH_MISMATCH`: it co-fires with it on the same site in the same instances."""

    code = "ASSIGNMENT_TRUNCATION"
    rule = AssignmentRule.TRUNCATION
    message = "Assignment right-hand side is wider than its target, causing implicit truncation"
    overlaps_with = ("ASSIGNMENT_WIDTH_MISMATCH",)
