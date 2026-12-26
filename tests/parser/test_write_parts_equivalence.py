"""`write_parts` gives what asking `assignment_left` and `unary_write_operand` separately gives, at every node.

It reads the kind once, so it is only right while no kind is both an assignment and a read-write unary expression; the first
test pins that, the second compares the two ways on every node of a source with each kind of write."""
from __future__ import annotations

from pathlib import Path

from src.pkg.parser.parse import parse_file
from src.pkg.parser.syntax_kinds import ASSIGNMENT_KINDS, READ_WRITE_UNARY_KINDS
from src.pkg.parser._syntax_queries.access import assignment_left, unary_write_operand, write_parts
from src.pkg.parser.traversal.preorder import preorder
from src.pkg.parser._syntax_queries.procedural.syntax_walks import syntax_children

SOURCE = """
module m(input logic clk, input logic [3:0] a, output logic [3:0] y, output logic [3:0] z);
  logic [3:0] r, s, t;
  integer i;
  assign y = a;
  always_ff @(posedge clk) begin
    r <= a;
    s <= #1 r;
    i++;
    --i;
    t += a;
    t <<= 1;
    z = (t = a) + 1;
  end
  always_comb begin
    for (i = 0; i < 2; i++) z[i] = a[i];
  end
endmodule
"""


def test_no_kind_is_both_an_assignment_and_a_read_write_unary_expression() -> None:
    assert not set(ASSIGNMENT_KINDS) & set(READ_WRITE_UNARY_KINDS)


def test_write_parts_agree_with_the_two_questions_at_every_node(tmp_path: Path) -> None:
    path = tmp_path / "writes.sv"
    path.write_text(SOURCE, encoding="utf-8")
    root = parse_file(str(path)).root
    nodes = list(preorder(root, syntax_children))
    writes = [node for node in nodes if assignment_left(node) is not None or unary_write_operand(node) is not None]
    assert len(writes) >= 8, "the source did not reach each kind of write"
    for node in nodes:
        assert write_parts(node) == (assignment_left(node), unary_write_operand(node))
