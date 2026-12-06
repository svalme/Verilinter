from typing import Any

from ...vocabulary.symbols.storage_kind import StorageKind
from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ..base_symbol_rule import BaseSymbolRule
from ...semantic.symbol_table import SymbolTable
from ..symbol_rule_runner import symbol_rule_runner
from .driver_conflicts import ConflictKind, driver_conflicts


@symbol_rule_runner.register
class MultipleNetDriversRule(BaseSymbolRule):
    """Flags a signal with more than one continuous driver (two continuous assigns) when it is not known to be a
    variable. A net resolves its drivers, so the code is legal, and the value depends on what each driver
    drives, which is how a shared bus is built and how a second assign added by mistake looks. A variable accepts
    one continuous driver and no other writer: that pair is `NO_MULTIPLE_DRIVERS`."""

    code = "MULTIPLE_NET_DRIVERS"
    claim = Claim.RISK
    category = RuleCategory.SEMANTIC_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for conflict in driver_conflicts(symbol_table):
            if conflict.relation is not ConflictKind.RESOLVED:
                continue
            first_driver_loc = conflict.first_driver_location
            first_driver_line = first_driver_loc.get("line", 0) if isinstance(first_driver_loc, dict) else 0
            name = conflict.symbol.name
            if conflict.symbol.storage_kind is StorageKind.NET:
                message = (
                    f"Net '{name}' has more than one continuous driver, which the language resolves "
                    f"(first driver at line {first_driver_line})"
                )
            else:
                message = (
                    f"Signal '{name}' has more than one continuous driver, which is legal only for a net "
                    f"(first driver at line {first_driver_line})"
                )
            diagnostics.append(self.report_at(conflict.second_write.get("location") or {}, message))
        return diagnostics
