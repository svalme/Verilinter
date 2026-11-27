from typing import Any

from ....semantic.symbol_table import SymbolTable
from ...base_symbol_rule import BaseSymbolRule
from ...symbol_rule_runner import symbol_rule_runner
from .input_port_writes import input_port_writes


@symbol_rule_runner.register
class InputNetPortWriteRule(BaseSymbolRule):
    """Flags a write to an input port that is not known to be a variable: a net port (`input wire p`, `input p`).
    A continuous write to it is accepted and turns the port into an inout port, so the module drives a signal its
    parent also drives. An input port declared as a variable is `NO_INPUT_PORT_WRITE`."""

    code = "INPUT_NET_PORT_WRITE"
    claim = "risk"
    category = "semantic_correctness"
    default_profiles = ("rtl_strict", "sv_rtl_subset", "legacy_verilog")
    overlaps_with = ("NO_WRITE_ONLY_INPUT_PORT",)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        return [
            self.report_at(write.location, f"Input port '{write.name}' should not be written")
            for write in input_port_writes(symbol_table)
            if not write.is_variable
        ]
