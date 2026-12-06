from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....semantic.symbol_table import SymbolTable
from ...base_symbol_rule import BaseSymbolRule
from ...connection_analysis import child_port_count, extra_ordered_connections
from ...module_rule_runner import module_rule_runner


@module_rule_runner.register
class ExtraOrderedPortConnectionRule(BaseSymbolRule):
    code = "EXTRA_ORDERED_PORT_CONNECTION"
    claim = Claim.DEFECT
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for inst in symbol_table.instantiations:
            extras = extra_ordered_connections(symbol_table, inst)
            if not extras:
                continue
            port_count = child_port_count(symbol_table, inst)
            loc = dict(inst.get("location") or {})
            message = (
                f"Instance '{inst.get('instance_name')}' provides {len(extras)} more positional "
                f"connection(s) than module '{inst.get('child_module')}' has ports ({port_count})"
            )
            diagnostics.append(self.report_at(loc, message))
        return diagnostics
