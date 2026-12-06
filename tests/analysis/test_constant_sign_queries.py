"""Queries that say when a sign cannot change what a value means: a non-negative constant, a loop variable that counts up from zero."""
from __future__ import annotations

import pyslang as sl
import pytest

from src.pkg.analysis.expressions.constant_evaluation import has_only_non_negative_constant_values
from src.pkg.analysis.structures.loop_variables import is_non_negative_loop_variable


def _expression_after_equals(source: str):
    tree = sl.SyntaxTree.fromText(f"module m(input logic c, output logic [39:0] o); assign o = {source}; endmodule")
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
    ("expression", "expected"),
    [
        ("5", True),
        ("c ? 8 : 9", True),
        ("2**31 - 1", True),
        ("(c ? 8 : 9)", True),
        ("c ? 8 : -1", False),
        ("~0", False),
        ("-5", False),
        ("c ? (c ? 1 : 2) : 3", True),
        ("c ? (c ? 1 : -2) : 3", False),
    ],
)
def test_a_value_made_only_of_non_negative_constants_reads_the_same_either_way(expression: str, expected: bool) -> None:
    assert has_only_non_negative_constant_values(_expression_after_equals(expression)) is expected


def _loop_variable_uses(source: str, name: str) -> list[bool]:
    tree = sl.SyntaxTree.fromText(source)
    answers = []

    def walk(node) -> None:
        parent = node.parent
        if (
            node.kind.name == "IdentifierName"
            and str(node).strip() == name
            and parent is not None
            and parent.kind.name in ("LessThanExpression", "EqualityExpression")
        ):
            answers.append(is_non_negative_loop_variable(node))
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return answers


def test_a_loop_variable_that_counts_up_from_zero_is_never_negative() -> None:
    source = "module m; initial for (int j = 0; j < 4; j++) begin end endmodule"
    assert _loop_variable_uses(source, "j") == [True]


def test_a_loop_variable_written_in_the_body_may_be_negative() -> None:
    source = "module m; initial for (int j = 0; j < 4; j++) begin j = j - 5; end endmodule"
    assert _loop_variable_uses(source, "j") == [False]


def test_a_loop_variable_that_starts_negative_may_be_negative() -> None:
    source = "module m; initial for (int j = -1; j < 4; j++) begin end endmodule"
    assert _loop_variable_uses(source, "j") == [False]


def test_a_variable_declared_outside_and_assigned_in_the_header_counts() -> None:
    source = "module m; int i; initial for (i = 0; i < 4; i = i + 1) begin if (i == 2) begin end end endmodule"
    assert _loop_variable_uses(source, "i") == [True, True]


def test_a_variable_that_is_not_a_loop_variable_is_not_known_to_be_non_negative() -> None:
    source = "module m; int v; initial if (v == 2) begin end endmodule"
    assert _loop_variable_uses(source, "v") == [False]
