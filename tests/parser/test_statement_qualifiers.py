"""The `unique`, `priority` and `unique0` qualifier of an `if` or a `case`, as a value and as the keyword token's test."""
from __future__ import annotations

import pytest

from src.pkg.parser.parse import parse_text
from src.pkg.parser.syntax import (
    StatementQualifier,
    case_statement_unique_or_priority,
    conditional_statement_unique_or_priority,
    is_case_statement,
    is_conditional_statement,
    node_syntax_children,
)
from src.pkg.parser.traversal.preorder import preorder

DESIGN = """
module m(input logic [1:0] sel, input logic a, b, output logic [3:0] y);
  always_comb begin
    unique if (a) y = 4'd1; else y = 4'd2;
    priority if (a) y = 4'd1; else y = 4'd2;
    unique0 if (a) y = 4'd1; else y = 4'd2;
    if (a) y = 4'd1; else y = 4'd2;
    unique case (sel) 2'd0: y = 4'd0; default: y = 4'd1; endcase
    priority case (sel) 2'd0: y = 4'd0; default: y = 4'd1; endcase
    unique0 case (sel) 2'd0: y = 4'd0; default: y = 4'd1; endcase
    case (sel) 2'd0: y = 4'd0; default: y = 4'd1; endcase
  end
endmodule
"""


def _nodes() -> list[object]:
    tree = parse_text(DESIGN)
    return list(preorder(tree.root, lambda node: list(node_syntax_children(node))))


def test_an_if_statement_reads_its_qualifier_in_source_order() -> None:
    qualifiers = [conditional_statement_unique_or_priority(node) for node in _nodes() if is_conditional_statement(node)]

    assert qualifiers == [StatementQualifier.UNIQUE, StatementQualifier.PRIORITY, StatementQualifier.UNIQUE0, None]


def test_a_case_statement_reads_its_qualifier_in_source_order() -> None:
    qualifiers = [case_statement_unique_or_priority(node) for node in _nodes() if is_case_statement(node)]

    assert qualifiers == [StatementQualifier.UNIQUE, StatementQualifier.PRIORITY, StatementQualifier.UNIQUE0, None]


def test_a_qualifier_is_not_read_from_the_other_kind_of_statement() -> None:
    nodes = _nodes()

    assert all(conditional_statement_unique_or_priority(node) is None for node in nodes if is_case_statement(node))
    assert all(case_statement_unique_or_priority(node) is None for node in nodes if is_conditional_statement(node))


def test_a_qualifier_equals_its_keyword() -> None:
    assert StatementQualifier.UNIQUE == "unique" and "priority" == StatementQualifier.PRIORITY
    assert [StatementQualifier(text) for text in ("unique", "priority", "unique0")] == list(StatementQualifier)
    with pytest.raises(ValueError):
        StatementQualifier("full")
