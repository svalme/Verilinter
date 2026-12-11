"""The case width sites: what one file records, and how the `full_case` half is judged in each instance."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis.case_coverage.case_sites import CaseWidthSite
from src.pkg.parser.parse import parse_text
from src.pkg.pipeline_assignments import judge_text_assignments
from src.pkg.workers import lint_single_tree
from tests.support.width_site_helpers import case_sites_of, write


def _outcomes(text: str):
    text = text.strip() + "\n"
    result = lint_single_tree("case.sv", parse_text(text, name="case.sv"), collect_case_sites=True)
    return judge_text_assignments({"case.sv": text}, [result]).case_outcomes


def _module(pragma: str, items: str, keyword: str = "case", ports: str = "input logic [2:0] a, output logic [7:0] y") -> str:
    return f"module m #(parameter int W = 3)({ports});\n  {pragma}\n  always_comb {keyword} (a)\n{items}\n  endcase\nendmodule"


FULL = "// synopsys full_case"
PARALLEL = "// synopsys parallel_case"


def _failing(text: str) -> list[int]:
    return sorted(o.site.position.line for o in _outcomes(text) if o.site.parallel_fails or o.failing)


def test_a_site_is_recorded_only_for_a_case_with_a_pragma(tmp_path: Path) -> None:
    items = "3'd0: y = 1;\n3'd1: y = 2;"
    assert len(case_sites_of(write(tmp_path, "a.sv", _module(FULL, items)))) == 1
    assert case_sites_of(write(tmp_path, "b.sv", _module("", items))) == []


def test_a_site_is_rebuilt_from_its_payload(tmp_path: Path) -> None:
    for pragma, keyword in ((FULL, "case"), (PARALLEL, "casez")):
        for site in case_sites_of(write(tmp_path, "a.sv", _module(pragma, "3'b1??: y = 1;\n3'b11?: y = 2;", keyword))):
            assert CaseWidthSite.from_payload(site.to_payload()) == site


def test_a_case_with_a_default_or_a_non_constant_item_has_no_coverage_to_judge(tmp_path: Path) -> None:
    for items in ("3'd0: y = 1;\ndefault: y = 2;", "a: y = 1;\n3'd0: y = 2;"):
        assert case_sites_of(write(tmp_path, "a.sv", _module(FULL, items))) == []


def test_the_items_that_leave_a_value_unmatched_are_reported_and_the_complete_set_is_not() -> None:
    assert _failing(_module(FULL, "3'd0: y = 1;\n3'd1: y = 2;")) == [3]
    assert _failing(_module(FULL, "3'd0, 3'd1, 3'd2, 3'd3: y = 1;\n3'd4, 3'd5, 3'd6, 3'd7: y = 2;")) == []


def test_a_wildcard_item_counts_every_value_it_matches() -> None:
    assert _failing(_module(FULL, "3'b1??: y = 1;\n3'b00?: y = 2;", "casez")) == [3]
    assert _failing(_module(FULL, "3'b1??: y = 1;\n3'b0??: y = 2;", "casez")) == []


def test_overlapping_items_under_parallel_case_are_reported_with_no_instance() -> None:
    outcomes = [o for o in _outcomes(_module(PARALLEL, "3'b1??: y = 1;\n3'b11?: y = 2;", "casez")) if o.site.parallel_fails]
    assert len(outcomes) == 1
    assert outcomes[0].failing == ()
    assert _failing(_module(PARALLEL, "3'b1??: y = 1;\n3'b01?: y = 2;", "casez")) == []


CHILD = """module child #(parameter int N = 3) (input logic [N-1:0] a, output logic [7:0] y);
  // synopsys full_case
  always_comb case (a)
    3'd0, 3'd1, 3'd2, 3'd3: y = 1;
    3'd4, 3'd5, 3'd6, 3'd7: y = 2;
  endcase
endmodule
module top;
  logic [2:0] p; logic [3:0] q; logic [7:0] r, s;
  child #(.N(3)) u_full (.a(p), .y(r));
  child #(.N(4)) u_wide (.a(q), .y(s));
endmodule"""


def test_each_instance_is_judged_on_its_own_selector_width() -> None:
    outcome = next(o for o in _outcomes(CHILD) if o.site.module.name == "child")
    assert [verdict.instances for verdict in outcome.failing] == [("top.u_wide",)]
    assert dict(outcome.failing[0].params) == {"N": "4"}


def test_a_case_in_a_branch_no_instance_elaborates_has_no_coverage_finding() -> None:
    text = _module(FULL, "3'd0: y = 1;").replace("  // synopsys full_case\n  always_comb case (a)\n3'd0: y = 1;\n  endcase", "  if (W > 100) begin : g\n  // synopsys full_case\n  always_comb case (a)\n3'd0: y = 1;\n  endcase\n  end")
    assert _failing(text) == []


def test_an_overlap_under_parallel_case_names_no_instance_even_when_coverage_fails_in_one() -> None:
    from tests.support.assignment_width_helpers import _diagnostics

    text = """module child #(parameter int N = 3) (input logic [N-1:0] a, output logic [7:0] y);
  // synopsys full_case parallel_case
  always_comb casez (a)
    3'b1??: y = 1;
    3'b11?: y = 2;
    3'b0??: y = 3;
  endcase
endmodule
module top;
  logic [2:0] p; logic [3:0] q; logic [7:0] r, s;
  child #(.N(3)) u_small (.a(p), .y(r));
  child #(.N(4)) u_wide (.a(q), .y(s));
endmodule"""
    findings = _diagnostics(text, "FULL_PARALLEL_CASE_NOT_HELD")
    assert len(findings) == 1
    assert not findings[0].get("instances")
    only_coverage = text.replace("3'b11?: y = 2;\n", "")
    findings = _diagnostics(only_coverage, "FULL_PARALLEL_CASE_NOT_HELD")
    assert [entry["instances"] for entry in findings[0]["instances"]] == [["top.u_wide"]]
