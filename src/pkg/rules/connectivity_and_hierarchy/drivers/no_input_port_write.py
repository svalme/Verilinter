from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....semantic.symbol_table import SymbolTable
from ...base_symbol_rule import BaseSymbolRule
from ...symbol_rule_runner import symbol_rule_runner
from .input_port_writes import input_port_writes


@symbol_rule_runner.register
class NoInputPortWriteRule(BaseSymbolRule):
    """Flags a write to an input port that the language rejects: any write to an input port declared as a variable
    (`input var p`), and a procedural write to an input port that is a net (a net cannot be procedurally assigned). A
    continuous write to an input port that is a net (`input wire p`, `input logic p`, `input p`) is accepted and
    coerced to an inout port, and is `INPUT_NET_PORT_WRITE`."""

    code = "NO_INPUT_PORT_WRITE"
    claim = Claim.DEFECT
    category = RuleCategory.SEMANTIC_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    overlaps_with = ("NO_WRITE_ONLY_INPUT_PORT",)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        return [
            self.report_at(write.location, f"Input port '{write.name}' should not be written")
            for write in input_port_writes(symbol_table).rejected
        ]
