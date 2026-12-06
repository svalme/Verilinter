from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...semantic.symbol_table import SymbolTable
from ..base_symbol_rule import BaseSymbolRule
from ..connection_analysis import unknown_named_parameter_override_names
from ..module_rule_runner import module_rule_runner


@module_rule_runner.register
class UnknownNamedParameterOverrideRule(BaseSymbolRule):
    code = "UNKNOWN_NAMED_PARAMETER_OVERRIDE"
    claim = Claim.DEFECT
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for inst in symbol_table.instantiations:
            unknown = unknown_named_parameter_override_names(symbol_table, inst)
            if not unknown:
                continue
            loc = dict(inst.get("location") or {})
            message = (
                f"Instance '{inst.get('instance_name')}' overrides parameters that do not exist on "
                f"module '{inst.get('child_module')}': {', '.join(unknown)}"
            )
            diagnostics.append(self.report_at(loc, message))
        return diagnostics
