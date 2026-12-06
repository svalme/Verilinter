from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ...base_symbol_rule import BaseSymbolRule
from ....resolvers.driver_resolver import DriverResolver
from ....vocabulary.symbols.port_direction import PortDirection
from ....semantic.symbol_table import SymbolTable
from ...symbol_rule_runner import symbol_rule_runner

SUBROUTINE_SCOPE_KINDS = ("task", "function")


@symbol_rule_runner.register
class UndrivenSubroutineOutputRule(BaseSymbolRule):
    code = "UNDRIVEN_SUBROUTINE_OUTPUT"
    claim = Claim.RISK
    mechanism = "omission"
    category = RuleCategory.SEMANTIC_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    overlaps_with = ("UNUSED_VARIABLE",)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        drivers = DriverResolver(symbol_table)

        for scope in symbol_table.scopes:
            if scope.kind not in SUBROUTINE_SCOPE_KINDS:
                continue
            for sym in scope.symbols.values():
                if sym.port_direction is not PortDirection.OUTPUT or drivers.writes(sym) or not sym.declarations:
                    continue

                loc = sym.declarations[0]
                diagnostic = self.report_at(loc, f"Output '{sym.name}' of {scope.kind} '{scope.name}' is never assigned")
                diagnostics.append(diagnostic)

        return diagnostics
