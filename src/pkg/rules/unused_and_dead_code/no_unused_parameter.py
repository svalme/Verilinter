from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.confidence import Confidence
from ...semantic.symbol_table import SymbolTable
from ...vocabulary.symbols.symbol_kind import SymbolKind
from ...vocabulary.symbols.scope_kind import ScopeKind
from ..base_symbol_rule import BaseSymbolRule
from ..symbol_rule_runner import symbol_rule_runner
from .unused_naming import is_intentionally_unused


@symbol_rule_runner.register
class NoUnusedParameterRule(BaseSymbolRule):
    code = "NO_UNUSED_PARAMETER"
    claim = Claim.RISK
    category = RuleCategory.SEMANTIC_CORRECTNESS
    confidence = Confidence.HEURISTIC
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []

        for scope in symbol_table.scopes:
            for sym in scope.symbols.values():
                if not sym.is_explicit_kind(SymbolKind.PARAMETER):
                    continue
                if sym.is_read or is_intentionally_unused(sym):
                    continue
                if getattr(sym.scope, "kind", None) == ScopeKind.PACKAGE:
                    continue

                loc = sym.declarations[0]
                diagnostic = self.report_at(loc, f"Unused parameter '{sym.name}'")
                diagnostics.append(diagnostic)

        return diagnostics
