"""Whether a node sits in a generate branch the default parameter values switch off: the answer of the cached question is
the answer of a plain climb from the node, at every node, for if / else, case with and without a default or a matching
item, a condition that cannot be evaluated, nested constructs and a loop."""
from __future__ import annotations

import pytest

from src.pkg.parser._syntax_queries.expressions.constant_evaluation import evaluate_constant_expression
from src.pkg.parser._syntax_queries.generate.blocks import in_inactive_generate_branch, taken_case_item
from src.pkg.parser._syntax_queries.node_kind_checks import is_case_generate_node, is_if_generate_node
from src.pkg.parser._syntax_queries.procedural.syntax_walks import node_syntax_children
from src.pkg.parser.parse import parse_text
from src.pkg.parser.traversal.preorder import preorder

DESIGNS = {
    "if_else": """
module top(input logic a, output logic [3:0] y);
  if (1) begin : on assign y[0] = a; end else begin : off assign y[1] = a; end
  if (0) begin : off2 assign y[2] = a; end else begin : on2 assign y[3] = a; end
endmodule
""",
    "else_if_chain": """
module top(input logic a, output logic [3:0] y);
  if (0) begin : b0 assign y[0] = a; end
  else if (0) begin : b1 assign y[1] = a; end
  else if (1) begin : b2 assign y[2] = a; end
  else begin : b3 assign y[3] = a; end
endmodule
""",
    "case_matching_and_default": """
module top(input logic a, output logic [3:0] y);
  case (2)
    1: begin : c1 assign y[0] = a; end
    2: begin : c2 assign y[1] = a; end
    default: begin : cd assign y[2] = a; end
  endcase
  case (9)
    1: begin : d1 assign y[3] = a; end
    default: begin : dd assign y[0] = a; end
  endcase
endmodule
""",
    "case_without_match_or_default": """
module top(input logic a, output logic [3:0] y);
  case (9)
    1: begin : e1 assign y[0] = a; end
    2: begin : e2 assign y[1] = a; end
  endcase
endmodule
""",
    "unknown_condition": """
module top #(parameter P = 1)(input logic a, output logic [3:0] y);
  if (P) begin : u1 assign y[0] = a; end else begin : u2 assign y[1] = a; end
  case (P) 1: begin : u3 assign y[2] = a; end default: begin : u4 assign y[3] = a; end endcase
endmodule
""",
    "nested": """
module top(input logic a, output logic [3:0] y);
  if (1) begin : n1
    if (0) begin : n2 assign y[0] = a; end
    else begin : n3
      case (1) 1: begin : n4 assign y[1] = a; end default: begin : n5 assign y[2] = a; end endcase
    end
  end else begin : n6
    if (1) begin : n7 assign y[3] = a; end
  end
endmodule
""",
    "loop": """
module top(input logic [3:0] a, output logic [3:0] y);
  for (genvar i = 0; i < 4; i++) begin : g
    if (1) begin : h assign y[i] = a[i]; end else begin : k assign y[i] = ~a[i]; end
  end
endmodule
""",
}


def _plain_climb(raw: object, scope: object) -> bool:
    """The question as it was asked before it was cached: a climb from the node to the root."""
    child = raw
    seen = set()
    while id(child) not in seen:
        seen.add(id(child))
        parent = getattr(child, "parent", None)
        if parent is None:
            return False
        if is_if_generate_node(parent):
            condition = evaluate_constant_expression(getattr(parent, "condition", None), scope=scope)
            if condition is not None:
                else_clause = getattr(parent, "elseClause", None)
                in_then = child is getattr(parent, "block", None)
                in_else = else_clause is not None and child is else_clause
                if (in_then and condition == 0) or (in_else and condition != 0):
                    return True
        elif is_case_generate_node(parent) and any(child is item for item in getattr(parent, "items", None) or ()):
            taken = taken_case_item(parent, scope)
            if taken is not None and taken is not child:
                return True
        child = parent
    return False


@pytest.mark.parametrize("name", sorted(DESIGNS))
def test_the_answer_of_every_node_is_what_a_plain_climb_finds(name: str) -> None:
    tree = parse_text(DESIGNS[name])
    nodes = list(preorder(tree.root, lambda node: list(node_syntax_children(node))))
    cache: dict = {}

    expected = [_plain_climb(node, None) for node in nodes]
    cold = [in_inactive_generate_branch(node, None, cache) for node in nodes]
    warm = [in_inactive_generate_branch(node, None, cache) for node in nodes]
    plain = [in_inactive_generate_branch(node, None) for node in nodes]

    assert cold == expected and warm == expected and plain == expected


def test_the_designs_have_nodes_in_switched_off_branches_and_nodes_outside_them() -> None:
    answers = []
    for source in DESIGNS.values():
        tree = parse_text(source)
        answers += [in_inactive_generate_branch(n, None) for n in preorder(tree.root, lambda node: list(node_syntax_children(node)))]

    assert True in answers and False in answers


def test_two_scopes_with_different_parameter_values_do_not_share_an_answer() -> None:
    tree = parse_text(DESIGNS["unknown_condition"])
    nodes = list(preorder(tree.root, lambda node: list(node_syntax_children(node))))
    cache: dict = {}
    on, off = {"P": 1}, {"P": 0}

    with_on = [in_inactive_generate_branch(node, on, cache) for node in nodes]
    with_off = [in_inactive_generate_branch(node, off, cache) for node in nodes]
    again_on = [in_inactive_generate_branch(node, on, cache) for node in nodes]

    assert with_on == [_plain_climb(node, on) for node in nodes]
    assert with_off == [_plain_climb(node, off) for node in nodes]
    assert again_on == with_on and with_on != with_off
