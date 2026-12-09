"""Stage 2 for the assignment width rules: each site judged in each combination and generate scope of its module."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis.assignments.width_sites import AssignmentWidthSite
from src.pkg.elaboration.module_combos import Combination, ModuleCombinations, ModuleCombosRecord
from src.pkg.rules.width_and_signedness.assignment_stage2 import AssignmentRule, SiteStatus, judge_site
from src.pkg.semantic.models.assignment_record import AssignmentKind
from src.pkg.source_keys.keys import ModuleKey, SourceKey, SourcePosition
from tests.support.stage2_helpers import outcome_in, outcomes_of
from tests.support.width_site_helpers import write

LEAF = """module leaf #(parameter int N = 4)(input logic [N-1:0] a, output logic [3:0] c);
  assign c = a;
endmodule
"""
TWO_SIZES = LEAF + """module top;
  logic [1:0] a2; logic [7:0] a8; logic [3:0] c2, c8, c8b;
  leaf #(.N(2)) u_small(.a(a2), .c(c2));
  leaf #(.N(8)) u_large(.a(a8), .c(c8));
  leaf #(.N(8)) u_large2(.a(a8), .c(c8b));
endmodule
"""


def instances(verdicts) -> list[str]:
    return sorted(path for verdict in verdicts for path in verdict.instances)


def test_instances_that_disagree_are_judged_apart(tmp_path: Path) -> None:
    outcome = outcome_in(outcomes_of(write(tmp_path, "t.sv", TWO_SIZES)), "leaf")
    assert outcome.status is SiteStatus.JUDGED
    assert instances(outcome.failing(AssignmentRule.WIDTH_MISMATCH)) == ["top.u_large", "top.u_large2", "top.u_small"]
    assert instances(outcome.failing(AssignmentRule.TRUNCATION)) == ["top.u_large", "top.u_large2"]


def test_instances_that_agree_make_one_verdict_for_all_of_them(tmp_path: Path) -> None:
    outcome = outcome_in(outcomes_of(write(tmp_path, "t.sv", TWO_SIZES)), "leaf")
    assert len(outcome.verdicts) == 2
    (large,) = [verdict for verdict in outcome.verdicts if verdict.params == (("N", "8"),)]
    assert large.instances == ("top.u_large", "top.u_large2")


def test_a_clean_instance_does_not_hide_a_failing_one(tmp_path: Path) -> None:
    text = LEAF.replace("[3:0] c", "[1:0] c") + (
        "module top; logic [1:0] a2; logic [7:0] a8; logic [1:0] c2, c8;\n"
        "  leaf #(.N(2)) u_ok(.a(a2), .c(c2));\n  leaf #(.N(8)) u_bad(.a(a8), .c(c8));\nendmodule\n"
    )
    outcome = outcome_in(outcomes_of(write(tmp_path, "t.sv", text)), "leaf")
    assert instances(outcome.failing(AssignmentRule.WIDTH_MISMATCH)) == ["top.u_bad"]


def test_the_declared_default_is_not_judged_when_no_instance_uses_it(tmp_path: Path) -> None:
    text = LEAF.replace("[3:0] c", "[7:0] c") + (
        "module top; logic [7:0] a8; logic [7:0] c8; leaf #(.N(8)) u(.a(a8), .c(c8)); endmodule\n"
    )
    outcome = outcome_in(outcomes_of(write(tmp_path, "t.sv", text)), "leaf")
    assert [verdict.params for verdict in outcome.verdicts] == [(("N", "8"),)]
    assert outcome.failing(AssignmentRule.WIDTH_MISMATCH) == ()


def test_a_module_nothing_instantiates_is_judged_at_its_defaults(tmp_path: Path) -> None:
    outcome = outcome_in(outcomes_of(write(tmp_path, "t.sv", LEAF)), "leaf")
    assert outcome.status is SiteStatus.JUDGED
    assert [verdict.params for verdict in outcome.verdicts] == [(("N", "4"),)]


def test_a_branch_no_instance_elaborates_is_dead(tmp_path: Path) -> None:
    text = (
        "module g #(parameter bit ON = 0)(input logic [7:0] w, output logic [3:0] y);\n"
        "  if (ON) begin : gen_on\n    assign y = w;\n  end\n"
        "  else begin : gen_off\n    assign y = w[3:0];\n  end\nendmodule\n"
        "module top; logic [7:0] w; logic [3:0] y; g u(.w(w), .y(y)); endmodule\n"
    )
    outcomes = outcomes_of(write(tmp_path, "t.sv", text))
    on, off = outcome_in(outcomes, "g", 0), outcome_in(outcomes, "g", 1)
    assert on.status is SiteStatus.DEAD and on.verdicts == ()
    assert off.status is SiteStatus.JUDGED and off.failing(AssignmentRule.WIDTH_MISMATCH) == ()


def test_the_same_branch_is_judged_where_another_instance_elaborates_it(tmp_path: Path) -> None:
    text = (
        "module g #(parameter bit ON = 0)(input logic [7:0] w, output logic [3:0] y);\n"
        "  if (ON) begin : gen_on\n    assign y = w;\n  end\n"
        "  else begin : gen_off\n    assign y = w[3:0];\n  end\nendmodule\n"
        "module top; logic [7:0] w; logic [3:0] y1, y2; g #(.ON(0)) u0(.w(w), .y(y1)); g #(.ON(1)) u1(.w(w), .y(y2)); endmodule\n"
    )
    on = outcome_in(outcomes_of(write(tmp_path, "t.sv", text)), "g", 0)
    assert on.status is SiteStatus.JUDGED
    assert instances(on.failing(AssignmentRule.TRUNCATION)) == ["top.u1"]


def test_a_generate_loop_is_judged_in_each_iteration(tmp_path: Path) -> None:
    text = (
        "module g #(parameter int N = 3)(output logic [3:0] y);\n"
        "  for (genvar i = 0; i < N; i++) begin : g_loop\n    logic [i+2:0] x;\n    assign y = x;\n  end\n"
        "endmodule\nmodule top; logic [3:0] y; g u(.y(y)); endmodule\n"
    )
    outcome = outcome_in(outcomes_of(write(tmp_path, "t.sv", text)), "g")
    assert sorted(verdict.scope for verdict in outcome.verdicts) == ["g_loop[0]", "g_loop[1]", "g_loop[2]"]
    assert [verdict.scope for verdict in outcome.failing(AssignmentRule.TRUNCATION)] == ["g_loop[2]"]
    assert [verdict.scope for verdict in outcome.failing(AssignmentRule.WIDTH_MISMATCH)] == ["g_loop[0]", "g_loop[2]"]


def test_the_signedness_exemption_follows_the_value_in_each_instance(tmp_path: Path) -> None:
    text = (
        "module leaf #(parameter int P = 3)(output logic [7:0] c);\n  assign c = P;\nendmodule\n"
        "module top; logic [7:0] c1, c2; leaf #(.P(3)) pos(.c(c1)); leaf #(.P(-3)) neg(.c(c2)); endmodule\n"
    )
    outcome = outcome_in(outcomes_of(write(tmp_path, "t.sv", text)), "leaf")
    assert instances(outcome.failing(AssignmentRule.SIGNEDNESS_MISMATCH)) == ["top.neg"]


def test_a_header_shared_by_two_modules_is_judged_in_each(tmp_path: Path) -> None:
    write(tmp_path, "body.svh", "assign c = a;\n")
    text = (
        "module one(input logic [7:0] a, output logic [3:0] c);\n`include \"body.svh\"\nendmodule\n"
        "module two(input logic [3:0] a, output logic [3:0] c);\n`include \"body.svh\"\nendmodule\n"
        "module top; logic [7:0] a1; logic [3:0] a2, c1, c2; one u1(.a(a1), .c(c1)); two u2(.a(a2), .c(c2)); endmodule\n"
    )
    outcomes = outcomes_of(write(tmp_path, "h.sv", text), include_dirs=[str(tmp_path)])
    assert outcome_in(outcomes, "one").failing(AssignmentRule.TRUNCATION) != ()
    assert outcome_in(outcomes, "two").failing(AssignmentRule.WIDTH_MISMATCH) == ()


def test_assignments_a_macro_writes_are_each_judged(tmp_path: Path) -> None:
    text = (
        "`define FFL(q, d, load, r, clk) always_ff @(posedge clk) begin if (!clk) q <= (r); else if (load) q <= (d); end\n"
        "module m(input logic clk, input logic load, input logic [7:0] dd, output logic [3:0] qq);\n"
        "  `FFL(qq, dd, load, 4'd0, clk)\nendmodule\n"
    )
    outcomes = outcomes_of(write(tmp_path, "ffl.sv", text))
    reset, load = outcome_in(outcomes, "m", 0), outcome_in(outcomes, "m", 1)
    assert reset.failing(AssignmentRule.WIDTH_MISMATCH) == ()
    assert load.failing(AssignmentRule.TRUNCATION) != ()


def test_an_initializer_is_judged_against_the_declared_width(tmp_path: Path) -> None:
    text = "module m #(parameter int W = 4)(input logic [7:0] a);\n  logic [W-1:0] v = a;\nendmodule\nmodule top; m #(.W(4)) u4(.a(8'd0)); m #(.W(8)) u8(.a(8'd0)); endmodule\n"
    outcome = outcome_in(outcomes_of(write(tmp_path, "t.sv", text)), "m")
    assert instances(outcome.failing(AssignmentRule.TRUNCATION)) == ["top.u4"]


def test_a_leaf_with_no_known_width_in_a_combination_is_unresolved_and_not_judged(tmp_path: Path) -> None:
    (outcome,) = outcomes_of(write(tmp_path, "t.sv", LEAF + "module top; logic [3:0] a, c; leaf u(.a(a), .c(c)); endmodule\n"))[:1]
    site = outcome.site
    record = ModuleCombosRecord()
    combination = Combination((("N", "4"),))
    for leaf, entry in ((site.lhs, (4, False, None)), (site.rhs, None)):  # the right side holds two answers: nothing is known
        combination.scopes.setdefault("", {})[(SourceKey(leaf.path, leaf.span[0], leaf.span[1], leaf.call_site), leaf.is_name)] = entry
    record.module(site.module).combinations.append(combination)
    result = judge_site(site, record)
    assert result.status is SiteStatus.JUDGED
    assert len(result.unresolved) == 1
    assert all(result.failing(rule) == () for rule in AssignmentRule)


def test_a_site_outside_a_module_has_no_combination_to_judge_it_in() -> None:
    site = AssignmentWidthSite(SourcePosition("f.sv", 1, 1, 0), None, AssignmentKind.BLOCKING, None, None, False, False)
    assert judge_site(site, ModuleCombosRecord()).status is SiteStatus.NO_MODULE


def test_a_site_of_a_module_the_record_does_not_hold_is_dead() -> None:
    module = ModuleKey("m", SourceKey("f.sv", 1, 2))
    site = AssignmentWidthSite(SourcePosition("f.sv", 1, 1, 0), module, AssignmentKind.BLOCKING, None, None, False, False)
    assert judge_site(site, ModuleCombosRecord()).status is SiteStatus.DEAD
    record = ModuleCombosRecord()
    record.modules[module] = ModuleCombinations()
    assert judge_site(site, record).status is SiteStatus.DEAD


STRINGS = """module str(input logic s, output logic [63:0] wide, output logic [15:0] narrow);
  always_comb begin
    wide = "lui";
    wide = s ? "lui" : "jalr";
    narrow = "lui";
    narrow = s ? "ab" : "lui";
  end
endmodule
module top; logic s; logic [63:0] w; logic [15:0] n; str u(.s(s), .wide(w), .narrow(n)); endmodule
"""


def test_a_shorter_string_in_a_wider_target_is_not_a_mismatch_but_a_longer_one_truncates(tmp_path: Path) -> None:
    outcomes = outcomes_of(write(tmp_path, "t.sv", STRINGS))
    verdicts = [(index, bool(outcome_in(outcomes, "str", index).failing(AssignmentRule.TRUNCATION))) for index in range(4)]
    assert verdicts == [(0, False), (1, False), (2, True), (3, True)]
    assert not any(outcome.failing(AssignmentRule.WIDTH_MISMATCH) for outcome in outcomes if outcome.site.module.name == "str" and outcome.site.position.line < 5)
