"""The verdict of a call argument in each instance: width, bits lost, or signedness, by the direction the value goes.

Each case compiles a small design, records the formals and the leaves the sites name, and judges every site. An input is the
actual assigned to the formal, an output is the formal assigned to the actual, an inout is both."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis.call_arguments.call_argument_judgment import CallArgumentJudgment
from src.pkg.elaboration.width_walker import build_elaborated_widths
from src.pkg.rules.width_and_signedness.call_argument_stage2 import CallArgumentOutcome, SiteStatus, judge_call_argument_sites
from src.pkg.rules.width_and_signedness.combination_facts import wanted_of
from tests.support.width_site_helpers import call_argument_sites_of, write

DECLS = """module top #(parameter int W = 4)(input logic [7:0] w8, input logic [3:0] w4, input logic signed [3:0] s4, output logic [3:0] r4);
  function automatic logic [3:0] f4(input logic [3:0] a); return a; endfunction
  function automatic logic [7:0] f8(input logic [7:0] a); return a; endfunction
  function automatic logic [3:0] fu(input logic [3:0] a); return a; endfunction
  function automatic logic signed [3:0] fs(input logic signed [3:0] a); return a; endfunction
  function automatic logic [3:0] fw(input logic [W-1:0] a); return a[3:0]; endfunction
  function automatic logic [3:0] fd(input logic [3:0] a, input logic [7:0] b = 8'd1); return a + b[3:0]; endfunction
  function automatic logic [3:0] fr(ref logic [3:0] a); return a; endfunction
  task automatic t_out4(output logic [3:0] o); o = 4'd1; endtask
  task automatic t_out8(output logic [7:0] o); o = 8'd1; endtask
  task automatic t_outs(output logic signed [3:0] o); o = -4'sd1; endtask
  task automatic t_io4(inout logic [3:0] io); io = io + 4'd1; endtask
  task automatic t_io8(inout logic [7:0] io); io = io + 8'd1; endtask
  logic [3:0] n4; logic [7:0] n8; logic signed [3:0] ns4; logic [3:0] u4;
  initial begin
%s
  end
endmodule
"""


def _outcomes(tmp_path: Path, body: str) -> dict[str, CallArgumentOutcome]:
    """The outcome of each argument of the statements in `body`, by the text of the argument."""
    path = write(tmp_path, "d.sv", DECLS % body)
    sites = call_argument_sites_of(path)
    record = build_elaborated_widths([path], with_combos=True, wanted=wanted_of([], call_arguments=sites)).combos
    return {outcome.site.expr_text: outcome for outcome in judge_call_argument_sites(sites, record)}


def _judgment(tmp_path: Path, body: str, text: str) -> CallArgumentJudgment | None:
    outcome = _outcomes(tmp_path, body)[text]
    assert outcome.status is SiteStatus.JUDGED
    (verdict,) = outcome.verdicts
    return verdict.judgment


def test_an_input_wider_than_its_formal_differs_and_truncates(tmp_path: Path) -> None:
    judgment = _judgment(tmp_path, "    r4 = f4(w8);", "w8")
    assert judgment == CallArgumentJudgment(width=(4, 8), truncates=True)


def test_an_input_narrower_than_its_formal_differs_and_loses_nothing(tmp_path: Path) -> None:
    judgment = _judgment(tmp_path, "    n8 = f8(w4);", "w4")
    assert judgment == CallArgumentJudgment(width=(8, 4), truncates=False)


def test_an_input_as_wide_as_its_formal_has_no_verdict(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    r4 = f4(w4);", "w4") == CallArgumentJudgment()


def test_a_sum_is_sized_at_the_formal(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    r4 = f4(w4 + w4);", "w4 + w4") == CallArgumentJudgment()


def test_a_sum_with_an_operand_wider_than_the_formal_differs(tmp_path: Path) -> None:
    judgment = _judgment(tmp_path, "    r4 = f4(w4 + w8);", "w4 + w8")
    assert judgment is not None and judgment.width is not None and judgment.truncates


def test_a_sized_constant_that_fits_differs_and_loses_nothing(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    r4 = f4(8'd5);", "8'd5") == CallArgumentJudgment(width=(4, 8), truncates=False)


def test_a_sized_constant_that_does_not_fit_truncates(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    r4 = f4(8'd200);", "8'd200") == CallArgumentJudgment(width=(4, 8), truncates=True)


def test_an_unsized_literal_fills_the_formal(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    r4 = f4(5);", "5") == CallArgumentJudgment()


def test_an_output_whose_formal_is_wider_than_the_actual_truncates(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    t_out8(n4);", "n4") == CallArgumentJudgment(width=(8, 4), truncates=True)


def test_an_output_whose_formal_is_narrower_than_the_actual_differs_and_loses_nothing(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    t_out4(n8);", "n8") == CallArgumentJudgment(width=(4, 8), truncates=False)


def test_an_inout_truncates_whichever_side_is_wider(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    t_io4(n8);", "n8") == CallArgumentJudgment(width=(4, 8), truncates=True)
    assert _judgment(tmp_path, "    t_io8(n4);", "n4") == CallArgumentJudgment(width=(8, 4), truncates=True)


def test_an_inout_as_wide_as_its_formal_has_no_verdict(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    t_io4(n4);", "n4") == CallArgumentJudgment()


def test_a_signed_input_to_an_unsigned_formal_differs_in_sign(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    r4 = fu(s4);", "s4") == CallArgumentJudgment(signedness=(False, True))


def test_an_unsigned_input_to_a_signed_formal_differs_in_sign(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    ns4 = fs(u4);", "u4") == CallArgumentJudgment(signedness=(True, False))


def test_an_explicit_signedness_cast_states_the_intent(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    ns4 = fs($signed(u4));", "$signed(u4)") == CallArgumentJudgment()


def test_a_cast_that_leaves_the_sign_different_from_the_formal_is_still_intent(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    ns4 = fs($unsigned(s4));", "$unsigned(s4)") == CallArgumentJudgment()


def test_an_unsized_decimal_literal_has_no_sign_that_matters(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    r4 = fu(1);", "1") == CallArgumentJudgment()
    judgment = _judgment(tmp_path, "    r4 = fu(-1);", "-1")
    assert judgment is not None and judgment.signedness == (False, True)


def test_a_shifted_unsized_literal_takes_its_sign_from_the_literal_and_has_none_that_matters(tmp_path: Path) -> None:
    judgment = _judgment(tmp_path, "    r4 = fu(1 << w4);", "1 << w4")
    assert judgment is not None and judgment.signedness is None


def test_a_cast_widening_into_the_formal_is_intended(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    n8 = f8($signed(w4));", "$signed(w4)") == CallArgumentJudgment()


def test_a_signed_constant_that_is_not_negative_reads_the_same(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    r4 = fu(4'sd5);", "4'sd5") == CallArgumentJudgment()
    assert _judgment(tmp_path, "    r4 = fu(-4'sd5);", "-4'sd5") == CallArgumentJudgment(signedness=(False, True))


def test_an_output_whose_formal_is_signed_returned_to_an_unsigned_variable_differs_in_sign(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    t_outs(u4);", "u4") == CallArgumentJudgment(signedness=(True, False))


def test_an_output_returned_to_a_concatenation_has_no_sign_to_compare(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    t_outs({u4[1:0], u4[1:0]});", "{u4[1:0], u4[1:0]}") == CallArgumentJudgment()


def test_a_ref_argument_is_not_judged(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    r4 = fr(u4);", "u4") is None


def test_an_argument_the_call_leaves_out_has_no_site(tmp_path: Path) -> None:
    outcomes = _outcomes(tmp_path, "    r4 = fd(w4);")
    assert set(outcomes) == {"w4"}


def test_a_formal_with_the_width_of_a_parameter_has_the_width_of_the_instance(tmp_path: Path) -> None:
    assert _judgment(tmp_path, "    r4 = fw(w4);", "w4") == CallArgumentJudgment()  # W = 4: the formal is as wide as the actual


def test_a_call_a_constant_condition_keeps_the_instance_from_reaching_is_not_judged(tmp_path: Path) -> None:
    body = "    if (W > 100) r4 = f4(w8);"
    assert _judgment(tmp_path, body, "w8") == CallArgumentJudgment()
    body = "    if (W > 1) r4 = f4(w8);"
    assert _judgment(tmp_path, body, "w8") == CallArgumentJudgment(width=(4, 8), truncates=True)


def test_two_instances_that_disagree_are_judged_apart(tmp_path: Path) -> None:
    text = """module child #(parameter int W = 4)(input logic [7:0] x, output logic [3:0] y);
  function automatic logic [3:0] f(input logic [W-1:0] a); return a[3:0]; endfunction
  logic [3:0] v;
  assign y = f(v);
endmodule
module top(input logic [7:0] x, output logic [3:0] ya, yb);
  child #(.W(4)) u_same(.x(x), .y(ya));
  child #(.W(2)) u_narrow(.x(x), .y(yb));
endmodule
"""
    path = write(tmp_path, "d.sv", text)
    sites = call_argument_sites_of(path)
    record = build_elaborated_widths([path], with_combos=True, wanted=wanted_of([], call_arguments=sites)).combos
    (outcome,) = judge_call_argument_sites(sites, record)
    assert outcome.status is SiteStatus.JUDGED
    by_params = {verdict.params: verdict for verdict in outcome.verdicts}
    assert by_params[(("W", "4"),)].judgment == CallArgumentJudgment()  # the formal is as wide as the 4-bit actual
    assert by_params[(("W", "2"),)].judgment == CallArgumentJudgment(width=(2, 4), truncates=True)
    assert {verdict.instances for verdict in outcome.verdicts} == {("top.u_same",), ("top.u_narrow",)}


def test_a_call_outside_every_module_has_no_module(tmp_path: Path) -> None:
    text = """package p;
  function automatic logic [3:0] f(input logic [3:0] a); return a; endfunction
  function automatic logic [3:0] g(input logic [7:0] b); return f(b); endfunction
endpackage
module top; endmodule
"""
    path = write(tmp_path, "d.sv", text)
    sites = call_argument_sites_of(path)
    record = build_elaborated_widths([path], with_combos=True, wanted=wanted_of([], call_arguments=sites)).combos
    (outcome,) = judge_call_argument_sites(sites, record)
    assert outcome.status is SiteStatus.NO_MODULE
