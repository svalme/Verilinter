"""FULL_PARALLEL_CASE_NOT_HELD judges the coverage and the overlap of a case in each instance."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis.case_coverage.case_items import CaseItemsSite
from src.pkg.handlers.register_handlers import *
from tests.support.assignment_width_helpers import _diagnostics
from tests.support.width_site_helpers import case_items_sites_of, write

CODE = "FULL_PARALLEL_CASE_NOT_HELD"
FULL = "// synopsys full_case"
PARALLEL = "// synopsys parallel_case"


def _module(pragma: str, items: str, keyword: str = "case", header: str = "#(parameter int W = 3)", decls: str = "") -> str:
    return (
        f"module m {header}(input logic [2:0] a, output logic [7:0] y);\n{decls}  {pragma}\n  always_comb {keyword} (a)\n{items}\n  endcase\nendmodule"
    )


def _lines(text: str) -> list[int]:
    return sorted(item["line"] for item in _diagnostics(text, CODE))


def _instances(diagnostic: dict) -> list[tuple[dict, list[str]]]:
    return [(entry["parameters"], entry["instances"]) for entry in diagnostic["instances"]]


def test_a_site_is_rebuilt_from_its_payload(tmp_path: Path) -> None:
    for pragma, keyword in ((FULL, "case"), (PARALLEL, "casez")):
        for site in case_items_sites_of(write(tmp_path, "a.sv", _module(pragma, "3'b1??: y = 1;\n3'b11?: y = 2;", keyword))):
            assert CaseItemsSite.from_payload(site.to_payload()) == site


def test_items_that_leave_a_value_unmatched_are_reported_and_a_complete_set_is_not() -> None:
    assert _lines(_module(FULL, "3'd0: y = 1;\n3'd1: y = 2;")) == [3]
    assert _lines(_module(FULL, "3'd0, 3'd1, 3'd2, 3'd3: y = 1;\n3'd4, 3'd5, 3'd6, 3'd7: y = 2;")) == []


def test_a_case_with_a_default_is_not_judged_for_coverage() -> None:
    assert _lines(_module(FULL, "3'd0: y = 1;\ndefault: y = 2;")) == []


def test_a_wildcard_item_counts_every_value_it_matches() -> None:
    assert _lines(_module(FULL, "3'b1??: y = 1;\n3'b00?: y = 2;", "casez")) == [3]
    assert _lines(_module(FULL, "3'b1??: y = 1;\n3'b0??: y = 2;", "casez")) == []


def test_an_item_that_names_a_constant_counts_as_its_value() -> None:
    decls = "  localparam logic [2:0] LOW = 3'd0;\n  localparam logic [2:0] HIGH = 3'd7;\n"
    assert _lines(_module(FULL, "LOW: y = 1;\nHIGH: y = 2;", decls=decls)) == [5]


def test_labels_that_name_constants_can_cover_every_value() -> None:
    decls = "  localparam logic [2:0] LOW = 3'd0;\n"
    items = "LOW, 3'd1, 3'd2, 3'd3: y = 1;\n3'd4, 3'd5, 3'd6, 3'd7: y = 2;"
    assert _lines(_module(FULL, items, decls=decls)) == []


def test_ranges_of_a_case_inside_count_every_value_they_hold() -> None:
    assert _lines(_module(FULL, "[3'd0:3'd3]: y = 1;\n[3'd4:3'd6]: y = 2;", "case")) == []  # a plain case: a range is not an item
    inside = _module(FULL, "[3'd0:3'd3]: y = 1;\n[3'd4:3'd6]: y = 2;").replace("case (a)", "case (a) inside")
    assert _lines(inside) == [3]
    whole = _module(FULL, "[3'd0:3'd3]: y = 1;\n[3'd4:3'd7]: y = 2;").replace("case (a)", "case (a) inside")
    assert _lines(whole) == []


def test_a_case_with_an_item_that_reads_a_runtime_signal_is_not_judged_for_coverage() -> None:
    assert _lines(_module(FULL, "a: y = 1;\n3'd0: y = 2;")) == []


def test_overlapping_items_under_parallel_case_are_reported_and_disjoint_ones_are_not() -> None:
    assert _lines(_module(PARALLEL, "3'b1??: y = 1;\n3'b11?: y = 2;", "casez")) == [3]
    assert _lines(_module(PARALLEL, "3'b1??: y = 1;\n3'b01?: y = 2;", "casez")) == []


def test_labels_that_name_the_same_constant_are_not_parallel() -> None:
    decls = "  localparam logic [2:0] A = 3'd1;\n  localparam logic [2:0] B = 3'd1;\n"
    assert _lines(_module(PARALLEL, "A: y = 1;\nB: y = 2;", decls=decls)) == [5]


def test_a_case_with_no_pragma_is_not_reported_however_incomplete_or_overlapping() -> None:
    assert _lines(_module("", "3'd0: y = 1;\n3'd0: y = 2;")) == []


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
    found = _diagnostics(CHILD, CODE)

    assert len(found) == 1
    assert _instances(found[0]) == [({"N": "4"}, ["top.u_wide"])]


def test_a_case_in_a_branch_no_instance_elaborates_has_no_finding() -> None:
    text = (
        "module m #(parameter int W = 3)(input logic [2:0] a, output logic [7:0] y);\n  if (W > 100) begin : g\n  // synopsys full_case\n"
        "  always_comb case (a)\n3'd0: y = 1;\n  endcase\n  end\nendmodule"
    )
    assert _lines(text) == []


def test_an_overlap_under_parallel_case_names_its_instances() -> None:
    text = """module child #(parameter bit TWO = 0) (input logic [2:0] a, output logic [7:0] y);
  localparam logic [2:0] FIRST = 3'd1;
  localparam logic [2:0] SECOND = TWO ? 3'd1 : 3'd2;
  // synopsys parallel_case
  always_comb case (a)
    FIRST: y = 1;
    SECOND: y = 2;
    default: y = 3;
  endcase
endmodule
module top;
  logic [2:0] p; logic [7:0] r, s;
  child #(.TWO(1)) u_same (.a(p), .y(r));
  child #(.TWO(0)) u_other (.a(p), .y(s));
endmodule"""
    found = _diagnostics(text, CODE)

    assert len(found) == 1
    assert [users for _, users in _instances(found[0])] == [["top.u_same"]]
