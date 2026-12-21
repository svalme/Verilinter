"""The index width sites: what one file records, and how each instance of a module is judged."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis.assignments.width_sites import WidthSiteFamily
from src.pkg.analysis.indexing.index_sites import IndexWidthSite
from src.pkg.parser.parse import parse_text
from src.pkg.pipeline.stage2 import judge_text_assignments
from src.pkg.pipeline.workers import lint_single_tree
from tests.support.width_site_helpers import index_sites_of, write


def _outcomes(text: str):
    text = text.strip() + "\n"
    result = lint_single_tree("case.sv", parse_text(text, name="case.sv"), site_families={WidthSiteFamily.INDEX})
    return judge_text_assignments({"case.sv": text}, [result]).outcomes_of(WidthSiteFamily.INDEX)


def _reporting_lines(text: str) -> list[int]:
    return sorted(outcome.site.position.line for outcome in _outcomes(text) if outcome.failing)


def _module(*statements: str, mem: str = "logic [7:0] mem [0:15];") -> str:
    body = "\n".join(f"  {statement}" for statement in statements)
    return f"module m #(parameter int D = 16)(input logic [1:0] i, input logic [3:0] j, output logic [7:0] o);\n  {mem}\n{body}\nendmodule"


def test_a_site_is_recorded_for_each_assignment_that_selects_an_array_element(tmp_path: Path) -> None:
    sites = index_sites_of(write(tmp_path, "s.sv", _module("assign o = mem[i];", "assign o = 8'd1;", "always_comb mem[j] = o;")))
    assert [site.position.line for site in sites] == [3, 5]
    assert all(site.module is not None and site.module.name == "m" for site in sites)


def test_a_select_of_a_vector_is_not_a_site(tmp_path: Path) -> None:
    sites = index_sites_of(write(tmp_path, "s.sv", _module("assign o = o[i];", "assign o = mem[0];")))
    assert [select.dimension for site in sites for select in site.selects] == [0]  # only `mem[0]`: `o` is a vector


def test_a_site_is_rebuilt_from_its_payload(tmp_path: Path) -> None:
    for site in index_sites_of(write(tmp_path, "s.sv", _module("assign o = mem[i];", "always_comb mem[j] = mem[i];"))):
        assert IndexWidthSite.from_payload(site.to_payload()) == site


def test_index_sites_are_not_collected_unless_asked(tmp_path: Path) -> None:
    path = write(tmp_path, "s.sv", _module("assign o = mem[i];"))
    payloads = lint_single_tree(str(path), parse_text(path.read_text()), site_families={WidthSiteFamily.ASSIGNMENT}).width_sites
    assert [payload["family"] for payload in payloads] == ["assignment"]


def test_an_index_narrower_than_the_dimension_needs_is_reported_and_one_that_covers_it_is_not() -> None:
    assert _reporting_lines(_module("assign o = mem[i];")) == [3]
    assert _reporting_lines(_module("assign o = mem[j];")) == []


def test_the_index_on_the_target_is_judged_like_the_one_on_the_right_side() -> None:
    assert _reporting_lines(_module("always_comb mem[i] = o;")) == [3]
    assert _reporting_lines(_module("always_comb mem[j] = o;")) == []


def test_a_dimension_of_one_element_needs_no_index_bits() -> None:
    assert _reporting_lines(_module("assign o = mem[i];", mem="logic [7:0] mem [0:0];")) == []


def test_an_unsized_literal_or_a_computed_index_has_no_plain_width() -> None:
    assert _reporting_lines(_module("assign o = mem[3];")) == []
    assert _reporting_lines(_module("assign o = mem[i + 1];")) == []


def test_a_compound_assignment_is_not_judged() -> None:
    assert _reporting_lines(_module("always_comb mem[i] += o;")) == []


CHILD = """module child #(parameter int DEPTH = 4)(input logic [1:0] idx, output logic [7:0] y);
  logic [7:0] mem [0:DEPTH-1];
  assign y = mem[idx];
endmodule
module top(input logic [1:0] idx, output logic [7:0] y1, y2);
  child #(.DEPTH(4)) u_fine (.idx(idx), .y(y1));
  child #(.DEPTH(16)) u_narrow (.idx(idx), .y(y2));
endmodule"""


def test_each_instance_is_judged_on_its_own_array_size() -> None:
    outcomes = [outcome for outcome in _outcomes(CHILD) if outcome.site.module.name == "child"]
    assert len(outcomes) == 1
    failing = outcomes[0].failing
    assert [verdict.instances for verdict in failing] == [("top.u_narrow",)]
    assert dict(failing[0].params) == {"DEPTH": "16"}
    assert (failing[0].judgment.needed, failing[0].judgment.have) == (4, 2)


def test_the_default_size_does_not_decide_when_no_instance_has_it() -> None:
    text = CHILD.replace("DEPTH = 4", "DEPTH = 16").replace(".DEPTH(16)", ".DEPTH(4)")
    assert [outcome for outcome in _outcomes(text) if outcome.failing] == []


def test_a_branch_no_instance_elaborates_has_no_finding() -> None:
    off = _module("if (D > 100) begin : g", "  assign o = mem[i];", "end")
    on = _module("if (D > 1) begin : g", "  assign o = mem[i];", "end")
    assert _reporting_lines(off) == []
    assert _reporting_lines(on) == [4]
