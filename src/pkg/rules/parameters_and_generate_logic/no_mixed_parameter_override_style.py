from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.symbols.binding_style import InstanceOverrideStyle
from ...semantic.symbol_table import SymbolTable
from ..base_symbol_rule import BaseSymbolRule
from ..module_rule_runner import module_rule_runner


@module_rule_runner.register
class NoMixedParameterOverrideStyleRule(BaseSymbolRule):
    code = "NO_MIXED_PARAMETER_OVERRIDE_STYLE"
    claim = Claim.DEFECT
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for inst in symbol_table.instantiations:
            if inst.get("parameter_override_style") is not InstanceOverrideStyle.MIXED:
                continue
            loc = dict(inst.get("location") or {})
            message = (
                f"Instance '{inst.get('instance_name')}' mixes named and ordered parameter overrides"
            )
            diagnostics.append(self.report_at(loc, message))
        return diagnostics
