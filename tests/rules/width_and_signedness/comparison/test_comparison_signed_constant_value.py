"""A signed operand whose value in the instance is not negative does not make a comparison mix signedness there."""
from __future__ import annotations

from tests.support.assignment_width_helpers import _diagnostics as _run

TWO_VALUES = """
module leaf #(parameter int P = 3)(input wire [3:0] u, output wire o);
  assign o = u < P;
endmodule
module top;
  wire [3:0] u;
  wire o0, o1, o2;
  leaf #(.P(-1)) u_negative(.u(u), .o(o0));
  leaf #(.P(3)) u_positive(.u(u), .o(o1));
  leaf #(.P(0)) u_zero(.u(u), .o(o2));
endmodule
"""
EXPRESSION = """
module leaf #(parameter int W = 4)(input wire [3:0] u, output wire o);
  assign o = u < (W - 3);
endmodule
module top;
  wire [3:0] u;
  wire o0, o1;
  leaf #(.W(4)) u_four(.u(u), .o(o0));
  leaf #(.W(2)) u_two(.u(u), .o(o1));
endmodule
"""
UNSIGNED_CONSTANT = """
module top #(parameter int unsigned K = 3)(input wire signed [3:0] s, output wire o);
  assign o = s < K;
endmodule
"""


def _instances(code: str) -> list[str]:
    found = _run(code, "COMPARISON_SIGNEDNESS_MISMATCH")
    return sorted(path for diagnostic in found for entry in diagnostic.get("instances", ()) for path in entry["instances"])


def test_only_the_instance_with_a_negative_value_mixes_signedness() -> None:
    assert _instances(TWO_VALUES) == ["top.u_negative"]


def test_a_constant_expression_is_judged_by_its_value_in_each_instance() -> None:
    assert _instances(EXPRESSION) == ["top.u_two"]


def test_an_unsigned_constant_against_a_signed_variable_is_still_reported() -> None:
    assert len(_run(UNSIGNED_CONSTANT, "COMPARISON_SIGNEDNESS_MISMATCH")) == 1
