"""Stage 2 for the truncation rule: a constant that fits the target loses no bit, whatever width it is declared with."""
from __future__ import annotations

from pathlib import Path

from src.pkg.rules.width_and_signedness.assignment_stage2 import AssignmentRule
from tests.rules.width_and_signedness.test_assignment_stage2 import instances
from tests.support.stage2_helpers import outcome_in, outcomes_of
from tests.support.width_site_helpers import write

PARAMETER = """module leaf #(parameter int V = 0)(output logic [3:0] y);
  assign y = V;
endmodule
module top;
  logic [3:0] y0, y1, y2, y3;
  leaf #(.V(3)) u_fits(.y(y0));
  leaf #(.V(15)) u_edge(.y(y1));
  leaf #(.V(16)) u_over(.y(y2));
  leaf #(.V(-1)) u_negative(.y(y3));
endmodule
"""
ARM = """module leaf #(parameter bit BIG = 1'b0)(input logic [7:0] n, output logic [3:0] y);
  assign y = BIG ? 8'd200 : 8'd7;
endmodule
module top;
  logic [7:0] n; logic [3:0] y0, y1;
  leaf #(.BIG(1'b0)) u_small(.n(n), .y(y0));
  leaf #(.BIG(1'b1)) u_big(.n(n), .y(y1));
endmodule
"""


def _outcome(tmp_path: Path, text: str):
    return outcome_in(outcomes_of(write(tmp_path, "t.sv", text)), "leaf")


def test_only_the_instances_whose_value_does_not_fit_truncate(tmp_path: Path) -> None:
    outcome = _outcome(tmp_path, PARAMETER)
    assert instances(outcome.failing(AssignmentRule.TRUNCATION)) == ["top.u_negative", "top.u_over"]


def test_the_largest_value_that_fits_is_clean_and_the_next_one_is_not(tmp_path: Path) -> None:
    outcome = _outcome(tmp_path, PARAMETER)
    reported = instances(outcome.failing(AssignmentRule.TRUNCATION))
    assert "top.u_edge" not in reported and "top.u_over" in reported


def test_the_width_mismatch_rule_still_names_every_instance(tmp_path: Path) -> None:
    outcome = _outcome(tmp_path, PARAMETER)
    assert instances(outcome.failing(AssignmentRule.WIDTH_MISMATCH)) == ["top.u_edge", "top.u_fits", "top.u_negative", "top.u_over"]


def test_the_value_of_the_arm_a_conditional_takes_is_the_one_that_must_fit(tmp_path: Path) -> None:
    outcome = _outcome(tmp_path, ARM)
    assert instances(outcome.failing(AssignmentRule.TRUNCATION)) == ["top.u_big"]
