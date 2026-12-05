"""An assignment nested in an expression is rejected or accepted by the language, never both and never neither, so exactly one
of `ASSIGNEQEXPR` (rejected) and `PARENTHESIZED_ASSIGNMENT_EXPRESSION` (accepted) reports it."""
from __future__ import annotations

import pytest

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.parser.syntax import ExpressionAssignmentUse, assignment_expression_use, is_assignment_expression, node_syntax_children
from src.pkg.parser.traversal.preorder import preorder
from src.pkg.rules.register_rules import rule_runner
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

REJECTED_CODE, ACCEPTED_CODE = "ASSIGNEQEXPR", "PARENTHESIZED_ASSIGNMENT_EXPRESSION"

# body -> how many nested assignments the language rejects, and how many it accepts
CASES = {
    "if (a = b) y = 1;": (1, 0),
    "if ((a = b)) y = 1;": (0, 1),
    "y = (a = b) ? 1 : 0;": (0, 1),
    "y = a = b;": (1, 0),
    "if ((a = #1 b)) y = 1;": (1, 0),
    "if ((a = b) && (b = a)) y = 1;": (0, 2),
    "if ((a = b) && (b = a)) y = 1; if (a = b) y = 0;": (1, 2),
    "a = b;": (0, 0),
    "for (int i = 0; i < 2; i++) y = a;": (0, 0),
}
MODULE = "module m(input logic b, output logic y);\n  logic a;\n  always_comb begin y = 0; {body} end\nendmodule\n"


def _run(body: str):
    symbol_table = SymbolTable()
    walker = Walker(dispatch)
    tree = parse_text(MODULE.format(body=body))
    walker.walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    return tree, [d["code"] for d in rule_runner.run(walker.results)]


@pytest.mark.parametrize(("body", "counts"), CASES.items())
def test_each_nested_assignment_is_reported_by_exactly_one_of_the_two_rules(body: str, counts: tuple[int, int]) -> None:
    tree, codes = _run(body)
    nodes = preorder(tree.root, lambda node: list(node_syntax_children(node)))
    uses = [assignment_expression_use(node) for node in nodes if is_assignment_expression(node)]

    assert (codes.count(REJECTED_CODE), codes.count(ACCEPTED_CODE)) == counts
    assert uses.count(ExpressionAssignmentUse.REJECTED) == counts[0]
    assert uses.count(ExpressionAssignmentUse.ACCEPTED) == counts[1]


def test_a_node_that_is_not_an_assignment_has_no_use() -> None:
    assert assignment_expression_use(None) is None
    assert assignment_expression_use(object()) is None
