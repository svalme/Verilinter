from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.category import RuleCategory
from ..base_symbol_rule import BaseSymbolRule
from ...resolvers.module_resolver import ModuleResolver
from ...semantic.symbol_table import SymbolTable
from ..module_rule_runner import module_rule_runner

@module_rule_runner.register
class UndefinedModuleRule(BaseSymbolRule):
    code = "UNDEFINED_MODULE"
    claim = Claim.DEFECT
    message = "Instantiation of undefined module"
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = ("rtl_strict", "sv_rtl_subset", "legacy_verilog")

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []

        modules = ModuleResolver(symbol_table)
        for name, loc in symbol_table.module_references:
            if modules.is_defined(name):
                continue

            diagnostic = self.report_at(loc, f"Instantiation of undefined module '{name}'")
            diagnostics.append(diagnostic)

        return diagnostics
