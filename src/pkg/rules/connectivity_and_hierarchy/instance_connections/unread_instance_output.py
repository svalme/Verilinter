from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....semantic.symbol_table import SymbolTable
from ...base_symbol_rule import BaseSymbolRule
from ...connection_analysis import unread_instance_output_details
from ...module_rule_runner import module_rule_runner


@module_rule_runner.register
class UnreadInstanceOutputRule(BaseSymbolRule):
    code = "UNREAD_INSTANCE_OUTPUT"
    claim = Claim.RISK
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for inst in symbol_table.instantiations:
            loc = dict(inst.get("location") or {})
            for port_name, signal_name in unread_instance_output_details(symbol_table, inst):
                message = (
                    f"Instance '{inst.get('instance_name')}' drives output port '{port_name}' "
                    f"onto '{signal_name}', but that signal appears unused outside the connection"
                )
                diagnostics.append(self.report_at(loc, message))
        return diagnostics
