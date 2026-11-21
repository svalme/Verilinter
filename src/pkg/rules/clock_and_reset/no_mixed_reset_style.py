from typing import Any

from ..base_symbol_rule import BaseSymbolRule
from ...semantic.classification import Classification
from ...semantic.symbol_table import SymbolTable
from ...vnodes.base_vnode import Location
from ..symbol_rule_runner import symbol_rule_runner


@symbol_rule_runner.register
class NoMixedResetStyleRule(BaseSymbolRule):
    code = "NO_MIXED_RESET_STYLE"
    category = "semantic_correctness"
    default_profiles = ("rtl_strict", "sv_rtl_subset", "legacy_verilog")

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []

        by_module: dict[str, list[tuple[Classification[str], Location]]] = {}
        for module_name, reset, location in symbol_table.reset_style_events:
            by_module.setdefault(module_name, []).append((reset, location))

        for module_name, module_events in by_module.items():
            # A block has a reset style only when it states a reset. An asynchronous block states one by
            # its edge signal; a synchronous block states one only by testing, in its top-level condition,
            # a signal the module also uses as an asynchronous reset. A block with no reset has no style.
            stated = [(reset, location) for reset, location in module_events if reset.is_stated]
            async_resets = frozenset().union(*(reset.evidence for reset, _loc in stated if reset.value == "async"))
            events = [
                (reset.value, location)
                for reset, location in stated
                if reset.value == "async" or reset.evidence & async_resets
            ]
            first_style: str | None = None
            for style, location in events:
                if first_style is None:
                    first_style = style
                    continue
                if style != first_style:
                    message = (
                        f"Module '{module_name}' mixes synchronous- and asynchronous-reset-style "
                        f"procedural blocks in the same module"
                    )
                    diagnostic = self.report_at(location, message)
                    diagnostics.append(diagnostic)
                    break

        return diagnostics
