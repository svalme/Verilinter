from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....semantic.symbol_table import SymbolTable
from ...base_symbol_rule import BaseSymbolRule
from ...connection_analysis import duplicate_named_port_names
from ...module_rule_runner import module_rule_runner


@module_rule_runner.register
class NoDuplicateNamedPortConnectionRule(BaseSymbolRule):
    code = "NO_DUPLICATE_NAMED_PORT_CONNECTION"
    claim = Claim.DEFECT
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for inst in symbol_table.instantiations:
            duplicates = duplicate_named_port_names(inst)
            if not duplicates:
                continue
            loc = dict(inst.get("location") or {})
            message = (
                f"Instance '{inst.get('instance_name')}' duplicates named port connections: "
                f"{', '.join(duplicates)}"
            )
            diagnostics.append(self.report_at(loc, message))
        return diagnostics
