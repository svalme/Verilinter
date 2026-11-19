"""`signedness_cast` recognizes the four casts that change the signedness and leave the width alone."""
from __future__ import annotations

import pyslang as sl
import pytest

from src.pkg.parser._syntax_queries.expressions.operand_shapes import signedness_cast


def _right_hand_side(source: str):
    tree = sl.SyntaxTree.fromText(f"module m(input logic [3:0] a, b, output logic [7:0] o); assign o = {source}; endmodule")
    found = []

    def walk(node) -> None:
        if node.kind.name == "ContinuousAssign":
            found.append(node.assignments[0].right)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return found[0]


@pytest.mark.parametrize(
    ("expression", "signed"),
    [("$signed(a)", True), ("$unsigned(a)", False), ("signed'(a)", True), ("unsigned'(a)", False)],
)
def test_the_four_signedness_casts_are_recognized(expression: str, signed: bool) -> None:
    cast = signedness_cast(_right_hand_side(expression))

    assert cast is not None
    assert cast[1] is signed
    assert "a" in str(cast[0])


@pytest.mark.parametrize("expression", ["8'(a)", "int'(a)", "$clog2(a)", "a + b", "a"])
def test_other_expressions_are_not_signedness_casts(expression: str) -> None:
    assert signedness_cast(_right_hand_side(expression)) is None
