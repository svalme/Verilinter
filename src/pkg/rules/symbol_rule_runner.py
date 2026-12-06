from typing import Any

from ..semantic.symbol_table import SymbolTable
from ..vocabulary.findings.rule_selection import RuleSelection
from .base_symbol_rule import BaseSymbolRule
from .rule_selection import allows_rule


class SymbolRuleRunner:
    """Runs `BaseSymbolRule` rules over a symbol table.

    Two instances exist, which differ only in the rules they hold and in when they run: `symbol_rule_runner` runs once
    per file on that file's table, and `module_rule_runner` runs once after the merge on the cross-file table.
    """

    def __init__(self, rules: list[BaseSymbolRule] | None = None) -> None:
        self._rules: list[BaseSymbolRule] = []
        if rules is not None:
            for rule in rules:
                self.add_rule(rule)

    def add_rule(self, rule: BaseSymbolRule) -> None:
        self._rules.append(rule)

    def register(self, rule_cls: type[BaseSymbolRule]) -> type[BaseSymbolRule]:
        self.add_rule(rule_cls())
        return rule_cls

    def for_selection(self, selection: RuleSelection | None) -> SymbolRuleRunner:
        if selection is None:
            return self
        return SymbolRuleRunner([rule for rule in self._rules if allows_rule(selection, rule)])

    def rules_for(self, selection: RuleSelection | None) -> list:
        """The rules a selection enables."""
        return list(self._selected_rules(selection))

    def _selected_rules(self, selection: RuleSelection | None) -> list[BaseSymbolRule]:
        if selection is None:
            return self._rules
        return [rule for rule in self._rules if allows_rule(selection, rule)]

    def run(
        self,
        symbol_table: SymbolTable,
        selection: RuleSelection | None = None,
    ) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []
        for rule in self._selected_rules(selection):
            diagnostics.extend(rule.run(symbol_table))
        return diagnostics

