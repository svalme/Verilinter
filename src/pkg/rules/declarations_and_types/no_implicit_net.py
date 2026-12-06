from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ..base_symbol_rule import BaseSymbolRule
from ...semantic.resolution import ResolutionStatus
from ...semantic.symbol_table import SymbolTable
from ..symbol_rule_runner import symbol_rule_runner


@symbol_rule_runner.register
class NoImplicitNetRule(BaseSymbolRule):
    code = "NO_IMPLICIT_NET"
    claim = Claim.RISK
    category = RuleCategory.SEMANTIC_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []

        for ref in symbol_table.unresolved_references:
            if ref.status is not ResolutionStatus.UNRESOLVED_IMPLICIT_NET or not ref.is_unresolved:
                continue
            if not ref.symbol.uses:
                continue

            loc = ref.symbol.uses[0]
            diagnostic = self.report_at(loc, f"Implicit net '{ref.name}' is not allowed")
            diagnostics.append(diagnostic)

        return diagnostics
