from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ..base_symbol_rule import BaseSymbolRule
from ...semantic.symbol_table import SymbolTable
from ..symbol_rule_runner import symbol_rule_runner

@symbol_rule_runner.register
class RedeclaredVariableRule(BaseSymbolRule):
    code = "REDECLARED_VARIABLE"
    claim = Claim.DEFECT
    category = RuleCategory.SEMANTIC_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []

        for scope in symbol_table.scopes:
            for sym in scope.symbols.values():
                if len(sym.declarations) > 1:
                    for loc in sym.declarations[1:]:
                        diagnostic = self.report_at(loc, f"Redeclared symbol '{sym.name}' (first declared at line {sym.declarations[0]['line']})")
                        diagnostics.append(diagnostic)

        return diagnostics
