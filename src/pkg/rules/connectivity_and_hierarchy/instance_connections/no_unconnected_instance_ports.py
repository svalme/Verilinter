from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....semantic.symbol_table import SymbolTable
from ...base_symbol_rule import BaseSymbolRule
from ...connection_analysis import unconnected_port_names
from ...module_rule_runner import module_rule_runner


@module_rule_runner.register
class NoUnconnectedInstancePortsRule(BaseSymbolRule):
    code = "NO_UNCONNECTED_INSTANCE_PORTS"
    claim = Claim.RISK
    mechanism = "omission"
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for inst in symbol_table.instantiations:
            names = unconnected_port_names(symbol_table, inst)
            if not names:
                continue
            loc = dict(inst.get("location") or {})
            message = (
                f"Instance '{inst.get('instance_name')}' of module '{inst.get('child_module')}' "
                f"leaves ports unconnected: {', '.join(names)}"
            )
            diagnostics.append(self.report_at(loc, message))
        return diagnostics
