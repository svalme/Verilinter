from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....semantic.symbol_table import SymbolTable
from ...base_symbol_rule import BaseSymbolRule
from ...connection_analysis import has_wildcard_port_connections
from ...module_rule_runner import module_rule_runner


@module_rule_runner.register
class NoWildcardPortConnectionRule(BaseSymbolRule):
    code = "NO_WILDCARD_PORT_CONNECTION"
    claim = Claim.CONVENTION
    category = RuleCategory.MODULE_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for inst in symbol_table.instantiations:
            if not has_wildcard_port_connections(inst):
                continue
            loc = dict(inst.get("location") or {})
            message = (
                f"Instance '{inst.get('instance_name')}' uses wildcard port connections (.*); "
                "prefer explicit named port bindings"
            )
            diagnostics.append(self.report_at(loc, message))
        return diagnostics
