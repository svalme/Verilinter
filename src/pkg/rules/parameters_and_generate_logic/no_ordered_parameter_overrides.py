from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...semantic.symbol_table import SymbolTable
from ..base_symbol_rule import BaseSymbolRule
from ..connection_analysis import has_ordered_parameter_overrides
from ..module_rule_runner import module_rule_runner


@module_rule_runner.register
class NoOrderedParameterOverridesRule(BaseSymbolRule):
    code = "NO_ORDERED_PARAMETER_OVERRIDES"
    claim = Claim.CONVENTION
    category = RuleCategory.MODULE_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for inst in symbol_table.instantiations:
            if not has_ordered_parameter_overrides(inst):
                continue
            loc = dict(inst.get("location") or {})
            message = (
                f"Instance '{inst.get('instance_name')}' uses ordered parameter overrides; "
                "prefer explicit named parameter bindings"
            )
            diagnostics.append(self.report_at(loc, message))
        return diagnostics
