from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....semantic.symbol_table import SymbolTable
from ...base_symbol_rule import BaseSymbolRule
from ...symbol_rule_runner import symbol_rule_runner
from .instance_driver_conflicts import multiple_instance_conflicts


@symbol_rule_runner.register
class MultipleInstanceDriverConflictRule(BaseSymbolRule):
    """Two or more instances bind their output or inout ports to the same variable. A variable accepts one
    continuous driver, so the language rules the pair out. The same connection to a net is legal and is
    `MULTIPLE_INSTANCE_NET_DRIVERS`."""

    code = "MULTIPLE_INSTANCE_DRIVER_CONFLICT"
    claim = Claim.DEFECT
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        return [
            self.report_at(conflict.location, conflict.message)
            for conflict in multiple_instance_conflicts(symbol_table)
            if conflict.ruled_out
        ]
