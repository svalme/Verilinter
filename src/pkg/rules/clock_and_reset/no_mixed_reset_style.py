from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_mutually_exclusive_branch_pair
from ..base_symbol_rule import BaseSymbolRule
from ...semantic.models import ResetStyle, ResetStyleEvent
from ...semantic.symbol_table import SymbolTable
from ..symbol_rule_runner import symbol_rule_runner


@symbol_rule_runner.register
class NoMixedResetStyleRule(BaseSymbolRule):
    code = "NO_MIXED_RESET_STYLE"
    claim = Claim.RISK
    category = RuleCategory.SEMANTIC_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []

        by_module: dict[str, list[ResetStyleEvent]] = {}
        for event in symbol_table.reset_style_events:
            by_module.setdefault(event.module_name, []).append(event)

        for module_name, module_events in by_module.items():
            # A block has a reset style only when it states a reset. An asynchronous block states one by
            # its edge signal; a synchronous block states one only by testing, in its top-level condition,
            # a signal the module also uses as an asynchronous reset. A block with no reset has no style.
            stated = [event for event in module_events if event.is_stated]
            async_resets = frozenset().union(*(event.evidence for event in stated if event.style is ResetStyle.ASYNC))
            events = [
                (event.style, event.location, event.branches)
                for event in stated
                if event.style is ResetStyle.ASYNC or event.evidence & async_resets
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
