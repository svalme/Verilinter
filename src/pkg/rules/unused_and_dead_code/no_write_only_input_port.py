from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ..base_symbol_rule import BaseSymbolRule
from ...resolvers.driver_resolver import DriverResolver, is_declared_default_write
from ...vocabulary.symbols.port_direction import PortDirection
from ...semantic.symbol_table import SymbolTable
from ...vocabulary.symbols.symbol_kind import SymbolKind
from ..symbol_rule_runner import symbol_rule_runner


@symbol_rule_runner.register
class NoWriteOnlyInputPortRule(BaseSymbolRule):
    code = "NO_WRITE_ONLY_INPUT_PORT"
    claim = Claim.RISK
    category = RuleCategory.SEMANTIC_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    overlaps_with = ("UNUSED_VARIABLE", "NO_INPUT_PORT_WRITE")

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        drivers = DriverResolver(symbol_table)

        for scope in symbol_table.scopes:
            for sym in scope.symbols.values():
                if not sym.is_explicit_kind(SymbolKind.VARIABLE):
                    continue
                if sym.port_direction is not PortDirection.INPUT:
                    continue
                writes = [e for e in drivers.other_writes(sym) if not is_declared_default_write(sym, e)]
                if not writes or sym.is_read:
                    continue

                loc = sym.declarations[0]
                diagnostic = self.report_at(loc, f"Input port '{sym.name}' is written but never read")
                diagnostics.append(diagnostic)

        return diagnostics
