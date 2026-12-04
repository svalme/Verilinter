"""A literal with no width of its own, asked about a node (strict) and about an operand (parentheses removed)."""
from __future__ import annotations

import pytest

from src.pkg.parser.parse import parse_text
from src.pkg.parser._syntax_queries.node_kind_checks import is_width_adaptive_literal
from src.pkg.parser._syntax_queries.procedural.syntax_walks import node_syntax_children
from src.pkg.parser.syntax import (
    has_operand_determined_sign,
    is_assignment_expression,
    is_width_adaptive_operand,
)
from src.pkg.parser.traversal.preorder import preorder

# right-hand side -> (the node itself is one, the operand is one)
CASES = {
    "0": (True, True),
    "'0": (True, True),
    "'1": (True, True),
    "'x": (True, True),
    "(0)": (False, True),
    "((('z)))": (False, True),
    "4'd0": (False, False),
    "a": (False, False),
    "(a)": (False, False),
    "a + 0": (False, False),
    "-0": (False, False),
}


def _right_hand_side(text: str):
    tree = parse_text(f"module m(input logic [3:0] a, output logic [3:0] y);\n  assign y = {text};\nendmodule\n")
    nodes = preorder(tree.root, lambda node: list(node_syntax_children(node)))
    return next(node.right for node in nodes if is_assignment_expression(node))


@pytest.mark.parametrize(("text", "expected"), CASES.items())
def test_the_strict_test_asks_the_node_and_the_operand_test_removes_parentheses(text: str, expected: tuple[bool, bool]) -> None:
    node = _right_hand_side(text)

    assert (is_width_adaptive_literal(node), is_width_adaptive_operand(node)) == expected


@pytest.mark.parametrize(("text", "expected"), CASES.items())
def test_an_operand_determines_its_sign_unless_it_is_a_literal_with_no_width(text: str, expected: tuple[bool, bool]) -> None:
    assert has_operand_determined_sign(_right_hand_side(text)) is (not expected[1])
