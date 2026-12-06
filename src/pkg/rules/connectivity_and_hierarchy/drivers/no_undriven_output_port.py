from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....resolvers.driver_resolver import driver_evidence
from ....semantic.driver_evidence import DriverEvidence
from ...base_symbol_rule import BaseSymbolRule
from ....vocabulary.symbols.port_direction import PortDirection
from ....semantic.symbol_table import SymbolTable
from ....vocabulary.symbols.symbol_kind import SymbolKind
from ...symbol_rule_runner import symbol_rule_runner


@symbol_rule_runner.register
class NoUndrivenOutputPortRule(BaseSymbolRule):
    code = "NO_UNDRIVEN_OUTPUT_PORT"
    claim = Claim.RISK
    mechanism = "omission"
    category = RuleCategory.SEMANTIC_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    overlaps_with = ("UNUSED_VARIABLE", "READ_BEFORE_WRITE")

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []

        for scope in symbol_table.scopes:
            for sym in scope.symbols.values():
                if not sym.is_explicit_kind(SymbolKind.VARIABLE):
                    continue
                if sym.port_direction is not PortDirection.OUTPUT:
                    continue
                if not sym.is_read:
                    continue
                # A port that something outside this file may drive is left alone.
                if driver_evidence(sym) is not DriverEvidence.NONE:
                    continue

                loc = sym.declarations[0]
                diagnostic = self.report_at(loc, f"Output port '{sym.name}' is read but never driven")
                diagnostics.append(diagnostic)

        return diagnostics
