"""The shift width sites: what one file records, and how each instance of a module is judged."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis.assignments.width_sites import WidthSiteFamily
from src.pkg.analysis.shifts.shift_sites import ShiftWidthSite
from src.pkg.parser.parse import parse_text
from src.pkg.pipeline.stage2 import judge_text_assignments
from src.pkg.pipeline.workers import lint_single_tree
from tests.support.width_site_helpers import shift_sites_of, write


def _outcomes(text: str):
    text = text.strip() + "\n"
    result = lint_single_tree("case.sv", parse_text(text, name="case.sv"), site_families={WidthSiteFamily.SHIFT})
    return judge_text_assignments({"case.sv": text}, [result]).outcomes_of(WidthSiteFamily.SHIFT)


def _reporting_lines(text: str) -> list[int]:
    return sorted(outcome.site.position.line for outcome in _outcomes(text) if outcome.failing)


def _module(*statements: str, ports: str = "input logic [3:0] a, output logic [3:0] o") -> str:
    body = "\n".join(f"  {statement}" for statement in statements)
    return f"module m #(parameter int S = 4)({ports});\n{body}\nendmodule"


def test_a_site_is_recorded_for_each_shift(tmp_path: Path) -> None:
    sites = shift_sites_of(write(tmp_path, "s.sv", _module("assign o = a << 1;", "assign o = a >>> 2;")))
    assert [site.position.line for site in sites] == [2, 3]
    assert all(site.module is not None and site.module.name == "m" for site in sites)


def test_two_shifts_that_start_together_are_two_sites(tmp_path: Path) -> None:
    sites = shift_sites_of(write(tmp_path, "s.sv", _module("assign o = a << 1 << 2;")))
    assert len(sites) == 2
    assert len({site.order for site in sites}) == 2


def test_a_site_is_rebuilt_from_its_payload(tmp_path: Path) -> None:
    for site in shift_sites_of(write(tmp_path, "s.sv", _module("assign o = a << S;", "assign o = (a << 1) >> (S + 1);"))):
        assert ShiftWidthSite.from_payload(site.to_payload()) == site


def test_shift_sites_are_not_collected_unless_asked(tmp_path: Path) -> None:
    path = write(tmp_path, "s.sv", _module("assign o = a << 1;"))
    payloads = lint_single_tree(str(path), parse_text(path.read_text()), site_families={WidthSiteFamily.ASSIGNMENT}).width_sites
    assert [payload["family"] for payload in payloads] == ["assignment"]


def test_the_amount_at_the_width_is_reported_and_the_one_below_is_not() -> None:
    assert _reporting_lines(_module("assign o = a << 4;")) == [2]
    assert _reporting_lines(_module("assign o = a << 3;")) == []


def test_a_negative_amount_is_reported_and_zero_is_not() -> None:
    assert _reporting_lines(_module("assign o = a << -1;")) == [2]
    assert _reporting_lines(_module("assign o = a << 0;")) == []


def test_a_runtime_amount_is_not_judged() -> None:
    assert _reporting_lines(_module("assign o = a << b;", ports="input logic [3:0] a, b, output logic [3:0] o")) == []


def test_a_constant_expression_amount_is_folded_in_the_instance() -> None:
    assert _reporting_lines(_module("assign o = a << (S + 2);")) == [2]
    assert _reporting_lines(_module("assign o = a << (S - 2);")) == []


def test_an_unsized_literal_operand_has_no_width_to_judge() -> None:
    assert _reporting_lines(_module("assign o = 1 << 32;")) == []
    assert _reporting_lines(_module("assign o = 4'd1 << 4;")) == [2]


def test_a_computed_operand_has_no_plain_width() -> None:
    assert _reporting_lines(_module("assign o = (a + a) << 8;")) == []
    assert _reporting_lines(_module("assign o = (a << 1) >> 4;")) == [2]


CHILD = """module child #(parameter int N = 8, parameter int SH = 2) (input logic [N-1:0] x, output logic [N-1:0] y);
  assign y = x << SH;
endmodule
module top;
  logic [7:0] p, q; logic [3:0] r, s;
  child #(.N(8), .SH(2)) u_fine (.x(p), .y(q));
  child #(.N(4), .SH(5)) u_over (.x(r), .y(s));
endmodule"""


def test_each_instance_is_judged_on_its_own_width_and_amount() -> None:
    outcomes = [outcome for outcome in _outcomes(CHILD) if outcome.site.module.name == "child"]
    assert len(outcomes) == 1
    failing = outcomes[0].failing
    assert [verdict.instances for verdict in failing] == [("top.u_over",)]
    assert dict(failing[0].params) == {"N": "4", "SH": "5"}


def test_the_default_value_does_not_decide_when_no_instance_has_it() -> None:
    text = """module child #(parameter int SH = 9) (input logic [7:0] x, output logic [7:0] y);
  assign y = x << SH;
endmodule
module top;
  logic [7:0] p, q;
  child #(.SH(2)) u (.x(p), .y(q));
endmodule"""
    assert [outcome for outcome in _outcomes(text) if outcome.failing] == []


def test_a_branch_no_instance_elaborates_has_no_finding() -> None:
    off = _module("if (S > 100) begin : g", "  assign o = a << 8;", "end")
    on = _module("if (S > 1) begin : g", "  assign o = a << 8;", "end")
    assert _reporting_lines(off) == []
    assert _reporting_lines(on) == [3]
