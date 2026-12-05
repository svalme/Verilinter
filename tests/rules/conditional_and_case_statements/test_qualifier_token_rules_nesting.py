"""The ban on `unique`, `priority` and `unique0` reads the statement that encloses the keyword, so a keyword is counted
once, for the statement that is written with it, however the statements nest."""
from __future__ import annotations

import pytest

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.rules.register_rules import rule_runner
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

CODES = ("NO_UNIQUE_IF", "NO_PRIORITY_IF", "NO_UNIQUE0_IF", "NO_UNIQUE_PRIORITY_CASE", "NO_UNIQUE0_CASE")
MODULE = "module m(input logic [2:0] k, input logic b, output logic z);\n{body}\nendmodule"
CASE = "case (k) 3'd0: z = 1; default: z = 0; endcase"


def _counts(body: str) -> dict[str, int]:
    symbol_table = SymbolTable()
    walker = Walker(dispatch)
    tree = parse_text(MODULE.format(body=body))
    walker.walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    found = [d["code"] for d in rule_runner.run(walker.results)]
    return {code: found.count(code) for code in CODES}


def _expect(**counts: int) -> dict[str, int]:
    return {code: counts.get(code, 0) for code in CODES}


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("always_comb begin unique if (b) z = 1; else z = 0; end", _expect(NO_UNIQUE_IF=1)),
        ("always_comb begin priority if (b) z = 1; else z = 0; end", _expect(NO_PRIORITY_IF=1)),
        ("always_comb begin unique0 if (b) z = 1; else z = 0; end", _expect(NO_UNIQUE0_IF=1)),
        # a qualified case inside a qualified if: each keyword belongs to its own statement
        (f"always_comb begin unique if (b) begin priority {CASE} end else z = 0; end", _expect(NO_UNIQUE_IF=1, NO_UNIQUE_PRIORITY_CASE=1)),
        (f"always_comb begin priority if (b) begin unique0 {CASE} end else z = 0; end", _expect(NO_PRIORITY_IF=1, NO_UNIQUE0_CASE=1)),
        # a qualified if inside a case item and inside an unqualified if
        (f"always_comb begin unique case (k) 3'd0: unique0 if (b) z = 1; else z = 0; default: z = 0; endcase end", _expect(NO_UNIQUE_PRIORITY_CASE=1, NO_UNIQUE0_IF=1)),
        ("always_comb begin if (b) begin unique if (b) z = 1; else z = 0; end else z = 0; end", _expect(NO_UNIQUE_IF=1)),
        # no qualifier anywhere
        (f"always_comb begin if (b) begin {CASE} end else z = 0; end", _expect()),
    ],
)
def test_each_keyword_is_counted_for_the_statement_written_with_it(body: str, expected: dict[str, int]) -> None:
    assert _counts(body) == expected


def test_a_keyword_deep_in_an_else_if_chain_is_counted_once() -> None:
    chain = "".join(f"else if (k == 3'd{index % 8} && b) z = 1; " for index in range(120))
    body = f"always_comb begin z = 0; if (b) z = 1; {chain}else begin unique if (b) z = 1; else z = 0; end end"

    assert _counts(body) == _expect(NO_UNIQUE_IF=1)
