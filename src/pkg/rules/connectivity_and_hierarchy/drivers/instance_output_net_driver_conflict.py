from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....semantic.symbol_table import SymbolTable
from ...base_symbol_rule import BaseSymbolRule
from ...symbol_rule_runner import symbol_rule_runner
from .instance_driver_conflicts import instance_output_conflicts


@symbol_rule_runner.register
class InstanceOutputNetDriverConflictRule(BaseSymbolRule):
    """An instance's output or inout port drives a signal that is not known to be a variable, and a continuous
    assign or another instance port also drives it. A net resolves its continuous drivers, so the code is legal,
    and the value depends on what each driver drives. A variable, or a procedural writer, makes the pair
    `INSTANCE_OUTPUT_DRIVER_CONFLICT`."""

    code = "INSTANCE_OUTPUT_NET_DRIVER_CONFLICT"
    claim = Claim.RISK
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        return [
            self.report_at(conflict.location, conflict.message)
            for conflict in instance_output_conflicts(symbol_table)
            if not conflict.ruled_out
        ]
