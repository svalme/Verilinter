from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.confidence import Confidence
from ..base_symbol_rule import BaseSymbolRule
from ...semantic.symbol_table import SymbolTable
from ...vocabulary.symbols.symbol_kind import SymbolKind
from ..symbol_rule_runner import symbol_rule_runner
from .unused_naming import is_intentionally_unused

@symbol_rule_runner.register
class UnusedVariableRule(BaseSymbolRule):
    code = "UNUSED_VARIABLE"
    claim = Claim.RISK
    category = RuleCategory.SEMANTIC_CORRECTNESS
    confidence = Confidence.HEURISTIC
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    overlaps_with = ("NO_UNDRIVEN_OUTPUT_PORT", "NO_WRITE_ONLY_VARIABLE", "NO_WRITE_ONLY_INPUT_PORT")

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []

        for scope in symbol_table.scopes:
            for sym in scope.symbols.values():
                if (
                    sym.kind is SymbolKind.VARIABLE
                    and not sym.uses
                    and not sym.is_function_return
                    and not is_intentionally_unused(sym)
                ):
                    loc = sym.declarations[0]
                    diagnostic = self.report_at(loc, f"Unused variable '{sym.name}'")
                    diagnostics.append(diagnostic)

        return diagnostics
