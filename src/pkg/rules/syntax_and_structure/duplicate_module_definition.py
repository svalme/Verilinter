from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ..base_symbol_rule import BaseSymbolRule
from ...semantic.symbol_table import SymbolTable
from ..module_rule_runner import module_rule_runner

@module_rule_runner.register
class DuplicateModuleDefinitionRule(BaseSymbolRule):
    code = "DUPLICATE_MODULE"
    claim = Claim.DEFECT
    message = "Duplicate module definition"
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []

        for name, scopes in symbol_table.modules.items():
            if len(scopes) <= 1:
                continue

            first = scopes[0]
            first_file = first.location.get("file") if first.location else first.file

            for scope in scopes[1:]:
                loc = scope.location or {}
                diagnostic = self.report_at(loc, f"Duplicate module '{name}' (first defined in {first_file})")
                if "file" not in diagnostic and scope.file:
                    diagnostic["file"] = scope.file
                diagnostics.append(diagnostic)

        return diagnostics
