from typing import Any

from src.pkg.rules.base_symbol_rule import BaseSymbolRule
from src.pkg.vocabulary.findings.rule_selection import RuleSelection
from src.pkg.rules.symbol_rule_runner import SymbolRuleRunner


class TestSymbolRuleRunnerSelection:
    def test_run_filters_by_category(self) -> None:
        runner = SymbolRuleRunner()

        class SemanticRule(BaseSymbolRule):
            code = "SEM"
            category = "semantic_correctness"

            def run(self, symbol_table: Any) -> list[dict[str, Any]]:
                return [{"code": self.code}]

        class OtherRule(BaseSymbolRule):
            code = "OTHER"
            category = "module_correctness"

            def run(self, symbol_table: Any) -> list[dict[str, Any]]:
                return [{"code": self.code}]

        runner.register(SemanticRule)
        runner.register(OtherRule)

        diagnostics = runner.run(
            object(),  # type: ignore[arg-type]
            RuleSelection(enabled_categories=frozenset({"semantic_correctness"})),
        )

        assert diagnostics == [{"code": "SEM"}]

    def test_run_filters_by_profile(self) -> None:
        runner = SymbolRuleRunner()

        class TaggedRule(BaseSymbolRule):
            code = "TAGGED"
            category = "module_correctness"
            default_profiles = ("rtl_strict",)

            def run(self, symbol_table: Any) -> list[dict[str, Any]]:
                return [{"code": self.code}]

        class OtherRule(BaseSymbolRule):
            code = "OTHER"
            category = "module_correctness"
            default_profiles = ("legacy_verilog",)

            def run(self, symbol_table: Any) -> list[dict[str, Any]]:
                return [{"code": self.code}]

        runner.register(TaggedRule)
        runner.register(OtherRule)

        diagnostics = runner.run(
            object(),  # type: ignore[arg-type]
            RuleSelection(enabled_profiles=frozenset({"rtl_strict"})),
        )

        assert diagnostics == [{"code": "TAGGED"}]
