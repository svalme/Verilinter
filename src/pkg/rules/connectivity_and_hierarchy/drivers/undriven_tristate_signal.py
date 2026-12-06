from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ...base_symbol_rule import BaseSymbolRule
from ...connection_analysis import signal_names_connected_to_instances
from ....semantic.driver_kind import DriverKind
from ....resolvers.driver_resolver import DriverResolver
from ....semantic.symbol_table import SymbolTable
from ....vocabulary.symbols.symbol_kind import SymbolKind
from ...symbol_rule_runner import symbol_rule_runner
from ....vocabulary.symbols.scope_kind import ScopeKind


@symbol_rule_runner.register
class UndrivenTristateSignalRule(BaseSymbolRule):
    code = "UNDRIVEN_TRISTATE_SIGNAL"
    claim = Claim.RISK
    category = RuleCategory.SEMANTIC_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        resolver = DriverResolver(symbol_table)

        for scope in symbol_table.scopes:
            if scope.kind != ScopeKind.MODULE or not scope.name:
                continue
            connected_names = signal_names_connected_to_instances(symbol_table, scope.name)

            for sym in scope.symbols.values():
                if sym.kind is not SymbolKind.VARIABLE or sym.is_port:
                    continue
                if sym.name in connected_names:
                    continue

                found = resolver.drivers(sym)
                if len(found) != 1:
                    continue
                (driver,) = found
                if resolver.kind_of(driver.id) is not DriverKind.TRISTATE_CONTINUOUS or driver.location is None:
                    continue

                loc = driver.location
                message = (
                    f"Signal '{sym.name}' is purely internal but only ever driven by a tri-state "
                    f"assignment; nothing can drive it when disabled, so it always resolves to X/Z then"
                )
                diagnostic = self.report_at(loc, message)
                diagnostics.append(diagnostic)

        return diagnostics
