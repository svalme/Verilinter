"""Constant folding of the six chained operators: `+`, `-`, `*`, `&`, `|` and `^`.

A chain of one operator is folded from the left, whatever its length. An operand that cannot be evaluated makes the
whole chain unknown. A chain does not take in an operator of another kind or a parenthesized group, which are evaluated
on their own.
"""
from __future__ import annotations

import operator
from functools import reduce

import pytest

from src.pkg.analysis.expressions.constant_evaluation import evaluate_constant_text_expression

OPERATORS = {
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
    "&": operator.and_,
    "|": operator.or_,
    "^": operator.xor,
}


@pytest.mark.parametrize("symbol", OPERATORS)
@pytest.mark.parametrize("operands", [(12, 10), (12, 10, 6), (13, 7, 5, 3, 2)])
def test_a_chain_is_folded_from_the_left(symbol: str, operands: tuple[int, ...]) -> None:
    expected = reduce(OPERATORS[symbol], operands)

    assert evaluate_constant_text_expression(symbol.join(str(value) for value in operands)) == expected


@pytest.mark.parametrize("symbol", OPERATORS)
def test_a_chain_of_hundreds_of_operands_gives_the_same_answer(symbol: str) -> None:
    operands = [(index % 7) + 1 for index in range(400)]

    assert evaluate_constant_text_expression(symbol.join(map(str, operands))) == reduce(OPERATORS[symbol], operands)


@pytest.mark.parametrize("symbol", OPERATORS)
@pytest.mark.parametrize("text", ["MISSING{s}3", "3{s}MISSING", "3{s}4{s}MISSING", "MISSING{s}4{s}5", "3{s}MISSING{s}5"])
def test_an_operand_that_is_unknown_makes_the_chain_unknown(symbol: str, text: str) -> None:
    assert evaluate_constant_text_expression(text.format(s=symbol)) is None


def test_subtraction_is_left_associative_and_a_parenthesized_group_is_its_own_value() -> None:
    assert evaluate_constant_text_expression("10-3-2") == 5
    assert evaluate_constant_text_expression("10-(3-2)") == 9


def test_a_chain_does_not_take_in_an_operator_of_another_kind() -> None:
    assert evaluate_constant_text_expression("2*3+4") == 10
    assert evaluate_constant_text_expression("2+3*4") == 14
    assert evaluate_constant_text_expression("8-2+1") == 7
    assert evaluate_constant_text_expression("6&3|8") == 10
    assert evaluate_constant_text_expression("6|3^5") == 6


def test_an_operand_that_is_a_chain_of_another_operator_is_folded_first() -> None:
    assert evaluate_constant_text_expression("1+2*3*4+5") == 30
    assert evaluate_constant_text_expression("(1+2)*(3+4)") == 21
