from typing import Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....resolvers.driver_resolver import driver_evidence
from ....semantic.driver_evidence import DriverEvidence
from ....resolvers.partial_drive import format_bit_runs, undriven_bits
from ...base_symbol_rule import BaseSymbolRule
from ....semantic.symbol_table import SymbolTable
from ....vocabulary.symbols.symbol_kind import SymbolKind
from ...symbol_rule_runner import symbol_rule_runner


@symbol_rule_runner.register
class NoUndrivenSignalRule(BaseSymbolRule):
    code = "NO_UNDRIVEN_SIGNAL"
    claim = Claim.RISK
    mechanism = "omission"
    category = RuleCategory.SEMANTIC_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []

        for scope in symbol_table.scopes:
            for sym in scope.symbols.values():
                if not sym.is_explicit_kind(SymbolKind.VARIABLE) or sym.is_port:
                    continue
                if not sym.is_read:
                    continue
                # A signal wired into a port connection whose direction is not known (the child
                # module is declared in no input file, or the signal is declared in a nested
                # scope), or a member of an interface with no visible user, may be driven by
                # something this file cannot see, so it is left alone.
                evidence = driver_evidence(sym)
                if evidence is DriverEvidence.UNSEEN:
                    continue
                message = None
                if evidence.is_driver_established:
                    runs = undriven_bits(sym)
                    if runs:
                        message = f"Signal '{sym.name}' is driven only in part: bits {format_bit_runs(runs)} are never driven"
                    else:
                        continue
                else:
                    message = f"Signal '{sym.name}' is read but never driven"

                loc = sym.declarations[0]
                diagnostic = self.report_at(loc, message)
                diagnostics.append(diagnostic)

        return diagnostics
