from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....semantic.symbol_table import SymbolTable
from ...base_symbol_rule import BaseSymbolRule
from ...symbol_rule_runner import symbol_rule_runner
from .instance_driver_conflicts import multiple_instance_conflicts


@symbol_rule_runner.register
class MultipleInstanceNetDriversRule(BaseSymbolRule):
    """Two or more instances bind their output or inout ports to the same signal, and the signal is not known to
    be a variable. A net resolves its drivers, so the code is legal, and the value depends on what each
    instance drives. A variable makes the pair `MULTIPLE_INSTANCE_DRIVER_CONFLICT`."""

    code = "MULTIPLE_INSTANCE_NET_DRIVERS"
    claim = Claim.RISK
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        return [
            self.report_at(conflict.location, conflict.message)
            for conflict in multiple_instance_conflicts(symbol_table)
            if not conflict.ruled_out
        ]
