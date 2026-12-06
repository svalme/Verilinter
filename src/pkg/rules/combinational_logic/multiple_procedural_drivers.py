from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ..base_symbol_rule import BaseSymbolRule
from ...semantic.symbol_table import SymbolTable
from ..symbol_rule_runner import symbol_rule_runner
from .driver_conflicts import ConflictKind, driver_conflicts


@symbol_rule_runner.register
class MultipleProceduralDriversRule(BaseSymbolRule):
    """Flags a variable written by more than one plain procedural block: two `always` blocks, an `initial` block
    beside an `always` block, or two `initial` blocks. The language allows this and gives the writes no order, so
    which write comes last can depend on the simulator. A risk, not an error: a variable written by an
    `always_comb`, `always_ff` or `always_latch` block, or by a continuous assign, beside another driver is
    `NO_MULTIPLE_DRIVERS`."""

    code = "MULTIPLE_PROCEDURAL_DRIVERS"
    claim = Claim.RISK
    category = RuleCategory.SEMANTIC_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for conflict in driver_conflicts(symbol_table):
            if conflict.relation is not ConflictKind.UNORDERED:
                continue
            first_driver_loc = conflict.first_driver_location
            first_driver_line = first_driver_loc.get("line", 0) if isinstance(first_driver_loc, dict) else 0
            message = (
                f"Variable '{conflict.symbol.name}' is written by more than one procedural block, "
                f"which the language does not order (first block at line {first_driver_line})"
            )
            diagnostics.append(self.report_at(conflict.second_write.get("location") or {}, message))
        return diagnostics
