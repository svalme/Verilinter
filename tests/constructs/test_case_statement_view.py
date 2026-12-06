"""The case-statement view gives, for every case statement, the same facts as the query functions it reads them from."""
from __future__ import annotations

import pytest

from src.pkg.parser.syntax import CasePragma
from src.pkg.parser._syntax_queries.statement_qualifiers import StatementQualifier
from src.pkg.constructs.case_statement import CaseStatementView, case_statement_view
from src.pkg.parser.parse import parse_text
from src.pkg.parser.syntax import case_item_expressions, case_statement_items, case_statement_unique_or_priority, has_default_case_item, is_case_statement, node_syntax_children
from src.pkg.analysis.structures.case_coverage import case_is_provably_not_full, case_selector_expression, case_statement_pragmas
from src.pkg.analysis.structures.case_patterns import has_case_overlapping_items, has_casex_casez_wildcard_case_item
from src.pkg.parser.traversal.preorder import preorder

DESIGN = """
module m(input logic [1:0] sel, input logic [3:0] w, output logic [3:0] y);
  always_comb begin
    case (sel)
      2'd0: y = 4'd0;
      2'd1: y = 4'd1;
      default: y = 4'd2;
    endcase
    case (sel)
      2'b00: y = 4'd0;
      2'b01: y = 4'd1;
    endcase
    case (sel)
      2'd1: y = 4'd1;
      2'b01: y = 4'd2;
      default: y = 4'd0;
    endcase
    casez (w)
      4'b1???: y = 4'd1;
      4'b01??: y = 4'd2;
      4'b????: y = 4'd3;
    endcase
    casex (w)
      4'bxxxx: y = 4'd0;
      default: y = 4'd1;
    endcase
    unique case (sel)
      2'd0: y = 4'd0;
      2'd1: y = 4'd1;
      2'd2: y = 4'd2;
      2'd3: y = 4'd3;
    endcase
    priority case (sel)
      2'd0: y = 4'd0;
      default: y = 4'd1;
    endcase
    // synopsys full_case parallel_case
    case (sel)
      2'd0: y = 4'd0;
      2'd1: y = 4'd1;
    endcase
    case (sel) inside
      2'd0, 2'd1: y = 4'd0;
      default: y = 4'd1;
    endcase
  end
endmodule
"""


@pytest.fixture(scope="module")
def tree():
    return parse_text(DESIGN)


def _nodes(tree) -> list[object]:
    return list(preorder(tree.root, lambda node: list(node_syntax_children(node))))


def test_every_fact_of_the_view_equals_the_function_it_reads(tree) -> None:
    cases = [node for node in _nodes(tree) if is_case_statement(node)]
    assert len(cases) == 9

    for raw in cases:
        view = case_statement_view(raw)
        assert isinstance(view, CaseStatementView)
        assert view.node is raw
        assert view.selector is case_selector_expression(raw)
        assert list(view.items) == case_statement_items(raw)
        assert view.has_default == has_default_case_item(raw)
        assert view.qualifier == case_statement_unique_or_priority(raw)
        assert view.has_overlapping_items == has_case_overlapping_items(raw)
        assert view.has_wildcard_only_item == has_casex_casez_wildcard_case_item(raw)
        assert view.pragmas(tree) == case_statement_pragmas(raw, tree)
        for item in view.items:
            assert list(view.expressions_of(item)) == case_item_expressions(item)
        for width in (None, 0, 1, 2, 4):
            assert view.is_provably_not_full(width) == case_is_provably_not_full(raw, width)


def test_the_design_reaches_each_value_of_every_fact(tree) -> None:
    views = [case_statement_view(node) for node in _nodes(tree) if is_case_statement(node)]

    assert {view.has_default for view in views} == {True, False}
    assert {view.qualifier for view in views} == {None, StatementQualifier.UNIQUE, StatementQualifier.PRIORITY}
    assert {view.has_overlapping_items for view in views} == {True, False}
    assert {view.has_wildcard_only_item for view in views} == {True, False}
    assert {view.pragmas(tree) for view in views} == {frozenset(), frozenset({CasePragma.FULL_CASE, CasePragma.PARALLEL_CASE})}
    assert {view.is_provably_not_full(2) for view in views} == {True, False}


def test_a_node_that_is_not_a_case_statement_has_no_view(tree) -> None:
    others = [node for node in _nodes(tree) if not is_case_statement(node)]

    assert others and all(case_statement_view(node) is None for node in others)
    assert case_statement_view(None) is None


def test_a_fact_is_read_once_and_kept(tree) -> None:
    raw = next(node for node in _nodes(tree) if is_case_statement(node))
    view = case_statement_view(raw)

    assert view.items is view.items
    assert view.selector is view.selector
