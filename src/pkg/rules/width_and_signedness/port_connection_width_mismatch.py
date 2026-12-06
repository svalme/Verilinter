from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.confidence import Confidence
from ...semantic.symbol_table import SymbolTable
from ..base_symbol_rule import BaseSymbolRule
from ..connection_analysis import (
    signedness_mismatch_details,
    width_mismatch_details,
    width_unknown_details,
)
from ..module_rule_runner import module_rule_runner


@module_rule_runner.register
class PortConnectionWidthMismatchRule(BaseSymbolRule):
    code = "PORT_CONNECTION_WIDTH_MISMATCH"
    needs_connection_widths = True
    claim = Claim.RISK
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for inst in symbol_table.instantiations:
            if inst.get("in_inactive_generate_branch"):
                continue
            loc = dict(inst.get("location") or {})
            for port_name, port_width, expr_text, expr_width in width_mismatch_details(symbol_table, inst):
                message = (
                    f"Instance '{inst.get('instance_name')}' connects port '{port_name}' "
                    f"width {port_width} to '{expr_text}' width {expr_width}"
                )
                diagnostics.append(self.report_at(loc, message))
        return diagnostics


@module_rule_runner.register
class PortConnectionWidthUnknownRule(BaseSymbolRule):
    code = "PORT_CONNECTION_WIDTH_UNKNOWN"
    needs_connection_widths = True
    claim = Claim.ANALYSIS_LIMIT
    category = RuleCategory.ANALYSIS_LIMITS
    confidence = Confidence.ANALYSIS_LIMIT
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for inst in symbol_table.instantiations:
            if inst.get("in_inactive_generate_branch"):
                continue
            loc = dict(inst.get("location") or {})
            for port_name, port_width, expr_text, expr_width in width_unknown_details(symbol_table, inst):
                message = (
                    f"Cannot infer width confidently for instance '{inst.get('instance_name')}' "
                    f"port '{port_name}' ({'known width ' + str(port_width) if port_width is not None else 'unknown port width'}) "
                    f"connected to '{expr_text}' ({'known width ' + str(expr_width) if expr_width is not None else 'unknown expression width'})"
                )
                diagnostics.append(self.report_at(loc, message))
        return diagnostics


@module_rule_runner.register
class PortConnectionSignednessMismatchRule(BaseSymbolRule):
    code = "PORT_CONNECTION_SIGNEDNESS_MISMATCH"
    claim = Claim.RISK
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for inst in symbol_table.instantiations:
            if inst.get("in_inactive_generate_branch"):
                continue
            loc = dict(inst.get("location") or {})
            for port_name, port_signed, expr_text, expr_signed in signedness_mismatch_details(
                symbol_table, inst
            ):
                message = (
                    f"Instance '{inst.get('instance_name')}' connects port '{port_name}' "
                    f"({'signed' if port_signed else 'unsigned'}) to '{expr_text}' "
                    f"({'signed' if expr_signed else 'unsigned'})"
                )
                diagnostics.append(self.report_at(loc, message))
        return diagnostics
