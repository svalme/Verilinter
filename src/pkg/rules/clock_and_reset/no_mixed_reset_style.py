from typing import Any

from ...parser.syntax import is_mutually_exclusive_branch_pair
from ..base_symbol_rule import BaseSymbolRule
from ...classifiers.classification import Classification
from ...semantic.symbol_table import SymbolTable
from ...vnodes.base_vnode import Location
from ..symbol_rule_runner import symbol_rule_runner

BranchSignature = tuple[tuple[str, int], ...]


@symbol_rule_runner.register
class NoMixedResetStyleRule(BaseSymbolRule):
    code = "NO_MIXED_RESET_STYLE"
    claim = "risk"
    category = "semantic_correctness"
    default_profiles = ("rtl_strict", "sv_rtl_subset", "legacy_verilog")

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []

        by_module: dict[str, list[tuple[Classification[str], Location, BranchSignature]]] = {}
        for module_name, reset, location, branches in symbol_table.reset_style_events:
            by_module.setdefault(module_name, []).append((reset, location, branches))

        for module_name, module_events in by_module.items():
            # A block has a reset style only when it states a reset. An asynchronous block states one by
            # its edge signal; a synchronous block states one only by testing, in its top-level condition,
            # a signal the module also uses as an asynchronous reset. A block with no reset has no style.
            stated = [(reset, location, branches) for reset, location, branches in module_events if reset.is_stated]
            async_resets = frozenset().union(*(reset.evidence for reset, _loc, _br in stated if reset.value == "async"))
            events = [
                (reset.value, location, branches)
                for reset, location, branches in stated
                if reset.value == "async" or reset.evidence & async_resets
            ]
            # Two blocks in different branches of one generate construct are never built together, so they do not
            # mix; a block is compared with the earlier blocks that can be built beside it.
            for index, (style, location, branches) in enumerate(events):
                if any(
                    earlier_style != style and not is_mutually_exclusive_branch_pair(earlier_branches, branches)
                    for earlier_style, _loc, earlier_branches in events[:index]
                ):
                    message = (
                        f"Module '{module_name}' mixes synchronous- and asynchronous-reset-style "
                        f"procedural blocks in the same module"
                    )
                    diagnostic = self.report_at(location, message)
                    diagnostics.append(diagnostic)
                    break

        return diagnostics
