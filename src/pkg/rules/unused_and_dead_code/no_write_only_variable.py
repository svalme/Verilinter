from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.confidence import Confidence
from ...resolvers.driver_resolver import DriverResolver
from ...semantic.symbol_table import SymbolTable
from ...vocabulary.symbols.symbol_kind import SymbolKind
from ..base_symbol_rule import BaseSymbolRule
from ..symbol_rule_runner import symbol_rule_runner
from .unused_naming import is_intentionally_unused


@symbol_rule_runner.register
class NoWriteOnlyVariableRule(BaseSymbolRule):
    code = "NO_WRITE_ONLY_VARIABLE"
    claim = Claim.RISK
    category = RuleCategory.SEMANTIC_CORRECTNESS
    confidence = Confidence.HEURISTIC
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    overlaps_with = ("UNUSED_VARIABLE", "UNREAD_INSTANCE_OUTPUT")

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        drivers = DriverResolver(symbol_table)

        for scope in symbol_table.scopes:
            for sym in scope.symbols.values():
                if not sym.is_explicit_kind(SymbolKind.VARIABLE):
                    continue
                if sym.is_port or is_intentionally_unused(sym):
                    continue
                # Only a write made here counts. A variable whose only writer is an instance output port is
                # UNREAD_INSTANCE_OUTPUT's finding (it names the instance and port), so it is not reported twice.
                if not drivers.other_writes(sym) or sym.is_read:
                    continue

                loc = sym.declarations[0]
                diagnostic = self.report_at(loc, f"Variable '{sym.name}' is written but never read")
                diagnostics.append(diagnostic)

        return diagnostics
