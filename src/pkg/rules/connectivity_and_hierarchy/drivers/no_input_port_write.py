from typing import Any

from ....semantic.symbol_table import SymbolTable
from ...base_symbol_rule import BaseSymbolRule
from ...symbol_rule_runner import symbol_rule_runner
from .input_port_writes import input_port_writes


@symbol_rule_runner.register
class NoInputPortWriteRule(BaseSymbolRule):
    """Flags a write to an input port that is declared as a variable (`input logic p`, `input var p`): the language
    rejects any write to it. A write to an input port that is a net is accepted (a continuous write turns the port
    into an inout port) and is `INPUT_NET_PORT_WRITE`."""

    code = "NO_INPUT_PORT_WRITE"
    claim = "defect"
    category = "semantic_correctness"
    default_profiles = ("rtl_strict", "sv_rtl_subset", "legacy_verilog")
    overlaps_with = ("NO_WRITE_ONLY_INPUT_PORT",)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        return [
            self.report_at(write.location, f"Input port '{write.name}' should not be written")
            for write in input_port_writes(symbol_table)
            if write.is_variable
        ]
