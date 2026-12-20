"""Stage 2 for the truncation rule: an instance that does not take the arm holding the wide value loses no bit there."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis.expressions.site_guards import SiteGuard, guard_blocks
from src.pkg.analysis.expressions.width_shapes.model import Leaf
from src.pkg.rules.width_and_signedness.assignment_stage2 import AssignmentRule
from tests.rules.width_and_signedness.test_assignment_stage2 import instances
from tests.support.stage2_helpers import outcome_in, outcomes_of
from tests.support.width_site_helpers import write

TERNARY = """module leaf #(parameter bit KEEP = 1'b0)(input logic [15:0] w, input logic [7:0] n, output logic [7:0] y);
  assign y = KEEP ? w : n;
endmodule
module top;
  logic [15:0] w; logic [7:0] n, y0, y1;
  leaf #(.KEEP(1'b0)) u_off(.w(w), .n(n), .y(y0));
  leaf #(.KEEP(1'b1)) u_on(.w(w), .n(n), .y(y1));
endmodule
"""
BRANCH = """module leaf #(parameter bit EN = 1'b0)(input logic [15:0] w, output logic [7:0] y);
  always_comb begin
    y = 8'd0;
    if (EN) y = w;
  end
endmodule
module top;
  logic [15:0] w; logic [7:0] y0, y1;
  leaf #(.EN(1'b0)) u_off(.w(w), .y(y0));
  leaf #(.EN(1'b1)) u_on(.w(w), .y(y1));
endmodule
"""
NESTED = """module leaf #(parameter bit A = 1'b0, parameter bit B = 1'b0)(input logic [15:0] w, input logic [7:0] n, output logic [7:0] y);
  assign y = A ? (B ? w : n) : n;
endmodule
module top;
  logic [15:0] w; logic [7:0] n, y0, y1, y2;
  leaf #(.A(1'b0), .B(1'b1)) u_a_off(.w(w), .n(n), .y(y0));
  leaf #(.A(1'b1), .B(1'b0)) u_b_off(.w(w), .n(n), .y(y1));
  leaf #(.A(1'b1), .B(1'b1)) u_on(.w(w), .n(n), .y(y2));
endmodule
"""


def _outcome(tmp_path: Path, text: str, index: int = 0):
    return outcome_in(outcomes_of(write(tmp_path, "t.sv", text)), "leaf", index)


def test_only_the_instance_that_takes_the_wide_arm_truncates(tmp_path: Path) -> None:
    outcome = _outcome(tmp_path, TERNARY)
    assert instances(outcome.failing(AssignmentRule.TRUNCATION)) == ["top.u_on"]


def test_the_width_mismatch_rule_reads_the_arm_the_instance_takes_too(tmp_path: Path) -> None:
    outcome = _outcome(tmp_path, TERNARY)
    assert instances(outcome.failing(AssignmentRule.WIDTH_MISMATCH)) == ["top.u_on"]


def test_only_the_instance_that_takes_the_if_branch_truncates(tmp_path: Path) -> None:
    outcome = _outcome(tmp_path, BRANCH, 1)  # the second site: the first is `y = 8'd0`
    for rule in (AssignmentRule.TRUNCATION, AssignmentRule.WIDTH_MISMATCH):
        assert instances(outcome.failing(rule)) == ["top.u_on"]


SIGNED = """module leaf #(parameter bit EN = 1'b0)(input logic signed [7:0] s, output logic [7:0] y);
  always_comb begin
    y = 8'd0;
    if (EN) y = s;
  end
endmodule
module top;
  logic signed [7:0] s; logic [7:0] y0, y1;
  leaf #(.EN(1'b0)) u_off(.s(s), .y(y0));
  leaf #(.EN(1'b1)) u_on(.s(s), .y(y1));
endmodule
"""
PRODUCT = """module leaf #(parameter bit EN = 1'b0)(input logic [7:0] a, input logic [7:0] b, output logic [7:0] y);
  always_comb begin
    y = 8'd0;
    if (EN) y = a * b;
  end
endmodule
module top;
  logic [7:0] a, b, y0, y1;
  leaf #(.EN(1'b0)) u_off(.a(a), .b(b), .y(y0));
  leaf #(.EN(1'b1)) u_on(.a(a), .b(b), .y(y1));
endmodule
"""


def test_the_signedness_and_arithmetic_rules_skip_the_instance_that_does_not_reach_the_branch(tmp_path: Path) -> None:
    signed = _outcome(tmp_path, SIGNED, 1)
    assert instances(signed.failing(AssignmentRule.SIGNEDNESS_MISMATCH)) == ["top.u_on"]
    product = _outcome(tmp_path, PRODUCT, 1)
    assert instances(product.failing(AssignmentRule.ARITHMETIC_TRUNCATION)) == ["top.u_on"]


def test_nested_conditionals_follow_the_arm_down_to_the_wide_value(tmp_path: Path) -> None:
    outcome = _outcome(tmp_path, NESTED)
    for rule in (AssignmentRule.TRUNCATION, AssignmentRule.WIDTH_MISMATCH):
        assert instances(outcome.failing(rule)) == ["top.u_on"]


def test_a_guard_blocks_only_when_its_condition_is_a_constant_that_gives_the_other_value() -> None:
    condition = Leaf("f.sv", (0, 2), True)
    constants = {condition: 0}
    guard = SiteGuard(condition, True)
    assert guard_blocks((guard,), constants.get)
    assert not guard_blocks((SiteGuard(condition, False),), constants.get)
    assert not guard_blocks((guard,), {}.get)
    assert not guard_blocks((), constants.get)


NARROW_ARM = """module leaf #(parameter bit KEEP = 1'b0)(input logic [3:0] n, input logic [7:0] w, output logic [7:0] y);
  assign y = KEEP ? w : n;
endmodule
module top;
  logic [3:0] n; logic [7:0] w, y0, y1;
  leaf #(.KEEP(1'b0)) u_narrow(.n(n), .w(w), .y(y0));
  leaf #(.KEEP(1'b1)) u_wide(.n(n), .w(w), .y(y1));
endmodule
"""
PRODUCT_ARM = """module leaf #(parameter bit KEEP = 1'b0)(input logic [7:0] a, input logic [7:0] b, input logic [7:0] n, output logic [7:0] y);
  assign y = KEEP ? a * b : n;
endmodule
module top;
  logic [7:0] a, b, n, y0, y1;
  leaf #(.KEEP(1'b0)) u_plain(.a(a), .b(b), .n(n), .y(y0));
  leaf #(.KEEP(1'b1)) u_product(.a(a), .b(b), .n(n), .y(y1));
endmodule
"""


def test_a_taken_arm_as_wide_as_the_target_is_clean_whatever_the_other_arm_is(tmp_path: Path) -> None:
    for rule in (AssignmentRule.WIDTH_MISMATCH, AssignmentRule.TRUNCATION):
        assert instances(_outcome(tmp_path, NARROW_ARM).failing(rule)) == (["top.u_narrow"] if rule is AssignmentRule.WIDTH_MISMATCH else [])


def test_the_arithmetic_rule_reads_the_capacity_of_the_taken_arm(tmp_path: Path) -> None:
    outcome = _outcome(tmp_path, PRODUCT_ARM)
    assert instances(outcome.failing(AssignmentRule.ARITHMETIC_TRUNCATION)) == ["top.u_product"]


SIGN_ARMS = """module leaf #(parameter bit KEEP = 1'b0)(input logic signed [7:0] s, input logic [7:0] u, output logic [7:0] y);
  assign y = KEEP ? s : u;
endmodule
module top;
  logic signed [7:0] s; logic [7:0] u, y0, y1;
  leaf #(.KEEP(1'b0)) u_off(.s(s), .u(u), .y(y0));
  leaf #(.KEEP(1'b1)) u_on(.s(s), .u(u), .y(y1));
endmodule
"""


def test_the_sign_of_a_conditional_comes_from_both_arms_whichever_is_taken(tmp_path: Path) -> None:
    outcome = _outcome(tmp_path, SIGN_ARMS)
    assert instances(outcome.failing(AssignmentRule.SIGNEDNESS_MISMATCH)) == []
