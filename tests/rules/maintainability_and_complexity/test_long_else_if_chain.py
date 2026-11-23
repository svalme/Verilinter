from src.pkg.parser.parse import parse_text
import pytest

from src.pkg.handlers.register_handlers import *
from src.pkg.rules.maintainability_and_complexity.long_else_if_chain import LongElseIfChainRule
from src.pkg.rules.register_rules import rule_runner
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker
from tests.support.parse_diagnostics import assert_no_parse_errors


def _chain(branches: int, first: str = "if") -> str:
    lines = [f"    {first} (sel == 8'd0) y = 8'd0;"]
    lines += [f"    else if (sel == 8'd{i}) y = 8'd{i};" for i in range(1, branches)]
    body = "\n".join(lines)
    return (
        "module top(input wire [7:0] sel, output reg [7:0] y);\n"
        "  always_comb begin\n"
        "    y = 8'd255;\n"
        f"{body}\n"
        "  end\n"
        "endmodule\n"
    )


def _diagnostics(code: str) -> list[dict]:
    symbol_table = SymbolTable()
    ctx = Context(scope=symbol_table.global_scope)
    walker = Walker(dispatch)

    tree = parse_text(code)
    assert_no_parse_errors("tests/rules/maintainability_and_complexity/test_long_else_if_chain.py", tree)
    walker.walk(tree.root, tree, ctx, symbol_table)

    return [d for d in rule_runner.run(walker.results) if d["code"] == "LONG_ELSE_IF_CHAIN"]


class TestLongElseIfChainRule:
    def test_rule_metadata(self) -> None:
        rule = LongElseIfChainRule()

        assert rule.code == "LONG_ELSE_IF_CHAIN"
        assert rule.category == "rtl_style"

    @pytest.mark.parametrize(("branches", "expected"), [(10, 0), (11, 1), (30, 1)])
    def test_reports_once_on_the_first_branch_past_the_limit(self, branches: int, expected: int) -> None:
        assert len(_diagnostics(_chain(branches))) == expected

    def test_reports_on_the_eleventh_branch(self) -> None:
        diagnostics = _diagnostics(_chain(11))

        assert [d["line"] for d in diagnostics] == [14]

    @pytest.mark.parametrize("first", ["unique if", "unique0 if", "priority if"])
    def test_a_qualified_chain_is_the_same_chain(self, first: str) -> None:
        assert len(_diagnostics(_chain(11, first))) == 1
