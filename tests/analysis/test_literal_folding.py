"""Folding an expression of literals alone: no name is read, and a deep chain does not use the call stack."""
from __future__ import annotations

import pytest

from src.pkg.analysis.expressions.literal_folding import fold_literal_expression
from src.pkg.parser.parse import parse_text


def _fold(expression: str) -> int | None:
    return fold_literal_expression(parse_text(expression).root)


@pytest.mark.parametrize(
    ("expression", "value"),
    [
        ("1", 1),
        ("4'hF", 15),
        ("1 + 1 == 2", 1),
        ("1 == 0", 0),
        ("1'b1 && 1'b0", 0),
        ("!0", 1),
        ("-(2 + 3)", -5),
        ("1 << 3", 8),
        ("7 / 2", 3),
        ("2 ** 3", 8),
        ("1 ? 5 : 6", 5),
        ("0 ? 5 : 6", 6),
        ("$clog2(9)", 4),
        ("int'(3)", 3),
        ("'1", 1),
    ],
)
def test_literals_fold_to_their_value(expression: str, value: int) -> None:
    assert _fold(expression) == value


@pytest.mark.parametrize(
    "expression",
    ["name", "name + 1", "0 && name", "1 ? name : 0", "1 / 0", "1 % 0", "2 ** 100", "$bits(name)", "pkg::NAME", "'x", "4'bx"],
)
def test_a_leaf_that_is_not_a_literal_leaves_the_value_unknown(expression: str) -> None:
    assert _fold(expression) is None


def test_a_deep_chain_folds_without_recursion_depth() -> None:
    assert _fold(" + ".join(["1"] * 3000)) == 3000
