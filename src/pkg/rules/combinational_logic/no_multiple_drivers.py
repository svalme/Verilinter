from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ..base_symbol_rule import BaseSymbolRule
from ...semantic.symbol_table import SymbolTable
from ..symbol_rule_runner import symbol_rule_runner
from .driver_conflicts import ConflictKind, driver_conflicts


@symbol_rule_runner.register
class NoMultipleDriversRule(BaseSymbolRule):
    """Flags a signal whose drivers the language rules out together: a continuous assign beside any other driver of
    a variable, an `always_comb`, `always_ff` or `always_latch` block beside any other process, a procedural write
    beside a continuous assign, or a pair this rule cannot place (a `final` block, a clocking block output beside a
    continuous assign). Two plain procedural blocks are legal and are reported by `MULTIPLE_PROCEDURAL_DRIVERS`;
    two continuous drivers of a signal that is not known to be a variable are legal (a net resolves them) and are
    reported by `MULTIPLE_NET_DRIVERS`."""

    code = "NO_MULTIPLE_DRIVERS"
    claim = Claim.DEFECT
    category = RuleCategory.SEMANTIC_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for conflict in driver_conflicts(symbol_table):
            if conflict.relation is not ConflictKind.ILLEGAL:
                continue
            first_driver_loc = conflict.first_driver_location
            first_driver_line = first_driver_loc.get("line", 0) if isinstance(first_driver_loc, dict) else 0
            message = (
                f"Variable '{conflict.symbol.name}' is written from multiple drivers "
                f"(first driver at line {first_driver_line})"
            )
            diagnostics.append(self.report_at(conflict.second_write.get("location") or {}, message))
        return diagnostics
