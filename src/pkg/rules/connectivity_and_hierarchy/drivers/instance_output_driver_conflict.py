from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....semantic.symbol_table import SymbolTable
from ...base_symbol_rule import BaseSymbolRule
from ...symbol_rule_runner import symbol_rule_runner
from .instance_driver_conflicts import instance_output_conflicts


@symbol_rule_runner.register
class InstanceOutputDriverConflictRule(BaseSymbolRule):
    """An instance's output or inout port drives a variable that something else in the module also writes, or
    drives a net that a procedural block also writes. A variable accepts one continuous driver and no other
    writer, so the language rules the pair out. Two continuous drivers of a net are legal and are
    `INSTANCE_OUTPUT_NET_DRIVER_CONFLICT`."""

    code = "INSTANCE_OUTPUT_DRIVER_CONFLICT"
    claim = Claim.DEFECT
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        return [
            self.report_at(conflict.location, conflict.message)
            for conflict in instance_output_conflicts(symbol_table)
            if conflict.ruled_out
        ]
