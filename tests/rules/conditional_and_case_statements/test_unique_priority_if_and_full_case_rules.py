"""UNIQUE_PRIORITY_IF_WITHOUT_ELSE and FULL_PARALLEL_CASE_NOT_HELD report the hazard that the code shows beside the
ban on the keyword or pragma (NO_UNIQUE_IF, NO_PRIORITY_IF, NO_FULL_PARALLEL_CASE): the ban reports every use, these
report the use that the standard says can issue a violation report, or that makes a pragma false."""
from __future__ import annotations

import pytest

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.rules.register_rules import rule_runner
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

IF_CODE = "UNIQUE_PRIORITY_IF_WITHOUT_ELSE"
CASE_CODE = "FULL_PARALLEL_CASE_NOT_HELD"
MODULE = "module m(input logic [2:0] a, input logic b, input logic [2:0] k, output logic [7:0] y, output logic z);\n{body}\nendmodule"


def _codes(body: str) -> list[str]:
    symbol_table = SymbolTable()
    walker = Walker(dispatch)
    tree = parse_text(MODULE.format(body=body))
    walker.walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    return [d["code"] for d in rule_runner.run(walker.results)]


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("always_comb begin z = 0; unique if (a == 0) z = 1; else if (a == 1) z = 0; end", 1),
        ("always_comb begin z = 0; priority if (b) z = 1; end", 1),
        ("always_comb begin unique if (a == 0) z = 1; else z = 0; end", 0),
        ("always_comb begin priority if (a == 0) z = 1; else if (a == 1) z = 0; else z = 1; end", 0),
        ("always_comb begin z = 0; unique0 if (b) z = 1; end", 0),
        ("always_comb begin z = 0; if (a == 0) z = 1; else if (a == 1) z = 0; end", 0),
        ("always_comb begin z = 0; priority if (a == 0) z = 1; else if (a == 1) z = 0; else if (a == 2) z = 1; end", 1),
    ],
)
def test_a_unique_or_priority_if_chain_without_a_final_else(body: str, expected: int) -> None:
    assert _codes(body).count(IF_CODE) == expected


def _case(pragma: str, keyword: str, items: str) -> str:
    return f"{pragma}\nalways_comb {keyword} (a)\n{items}\nendcase"


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (_case("// synopsys full_case", "case", "3'd0: y = 1;\n3'd1: y = 2;"), 1),
        (_case("// synopsys full_case", "case", "3'd0, 3'd1, 3'd2, 3'd3: y = 1;\n3'd4, 3'd5, 3'd6, 3'd7: y = 2;"), 0),
        (_case("// synopsys full_case", "case", "3'd0: y = 1;\ndefault: y = 2;"), 0),
        (_case("// synopsys parallel_case", "casez", "3'b1??: y = 1;\n3'b11?: y = 2;\ndefault: y = 3;"), 1),
        (_case("// synopsys parallel_case", "casez", "3'b1??: y = 1;\n3'b01?: y = 2;\ndefault: y = 3;"), 0),
        (_case("// synopsys full_case parallel_case", "casez", "3'b1??: y = 1;\n3'b0??: y = 2;"), 0),
        (_case("// synopsys full_case", "casez", "3'b1??: y = 1;\n3'b00?: y = 2;"), 1),
        (_case("// synopsys full_case", "case", "k: y = 1;\n3'd0: y = 2;"), 0),
        (_case("", "case", "3'd0: y = 1;"), 0),
    ],
)
def test_a_pragma_on_a_case_that_the_items_show_is_not_full_or_not_parallel(body: str, expected: int) -> None:
    assert _codes(body).count(CASE_CODE) == expected
