"""A module past the body cap is listed in the limits report when only the walk of the whole file set reaches the cap.

The record of one file walks that file's modules; the whole-set record walks every file together. A module that another
file instantiates with many width-affecting parameter values reaches the cap in the whole set alone, and the report
has to come from that record. The cap is lowered for the tests so a run takes a moment.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.elaboration import width_walker
from src.pkg.pipeline.engine import analyze
from src.pkg.vocabulary.findings.rule_selection import RuleSelection
from src.pkg.vocabulary.runs.analysis_need import AnalysisNeed

CAP = 20

CHILD = """module t #(parameter int W = 1, parameter int K = 0) (input logic [W-1:0] a, output logic [W-1:0] y);
  assign y = a;
endmodule
"""


def _top(count: int, override: str) -> str:
    return f"""module top (input logic clk);
  for (genvar i = 0; i < {count}; i++) begin : g
    logic [i:0] s;
    logic [i:0] o;
    t {override} u (.a(s), .y(o));
  end
endmodule
"""


def _limits(root: Path, top: str, child: str = CHILD, **options) -> list[tuple]:
    root.mkdir(parents=True, exist_ok=True)
    (root / "a_top.sv").write_bytes(top.encode("utf-8"))
    (root / "b_child.sv").write_bytes(child.encode("utf-8"))
    result = analyze([root / "a_top.sv", root / "b_child.sv"], jobs=1, **{"use_cache": False, **options})
    return list(result.limits.capped_modules)


@pytest.fixture(autouse=True)
def small_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", CAP)


def test_a_module_instantiated_from_another_file_with_more_widths_than_the_cap_is_reported_once(tmp_path: Path) -> None:
    limits = _limits(tmp_path, _top(CAP + 1, "#(.W(i + 1))"))

    assert len(limits) == 1
    name, file, line, _ = limits[0]
    assert (name, line) == ("t", 1)  # the line of the module declaration
    assert file.endswith("b_child.sv")


def test_the_same_design_with_exactly_the_cap_of_distinct_widths_is_not_reported(tmp_path: Path) -> None:
    assert _limits(tmp_path, _top(CAP, "#(.W(i + 1))")) == []


def test_many_instances_of_one_body_are_not_reported(tmp_path: Path) -> None:
    assert _limits(tmp_path, _top(CAP * 3, "#(.W(4))")) == []


def test_many_instances_that_differ_only_in_a_parameter_that_cannot_change_a_width_are_not_reported(tmp_path: Path) -> None:
    assert _limits(tmp_path, _top(CAP * 3, "#(.W(4), .K(i))")) == []


TREE = """module t #(parameter int unsigned N = 1) (output logic y);
  if (N != 0) begin : g
    t #(.N(N * 2)) l (.y(y));
    t #(.N(N * 2 + 1)) r (.y(y));
  end
  assign y = 1'b0;
endmodule
module top (output logic y);
  t #(.N(1)) u (.y(y));
endmodule
"""


def _tree_limits(path: Path, **options) -> list[tuple]:
    result = analyze([path], jobs=1, **{"use_cache": False, **options})
    return list(result.limits.capped_modules)


def test_a_module_that_reaches_the_cap_is_reported_once_whichever_rules_are_selected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "tree.sv"
    path.write_bytes(TREE.encode("utf-8"))
    judged_only = _tree_limits(path, rule_selection=RuleSelection(enabled_codes=frozenset({"ARRAY_INDEX_WIDTH_TOO_NARROW"})))
    both = _tree_limits(path)

    assert len(judged_only) == 1  # a selection of rules judged from the combinations does not skip a capped module silently
    assert judged_only == both


def test_the_limit_of_a_selection_of_judged_rules_comes_back_from_the_store(tmp_path: Path) -> None:
    path = tmp_path / "tree.sv"
    path.write_bytes(TREE.encode("utf-8"))
    store = tmp_path / "store.sqlite"
    only = RuleSelection(enabled_codes=frozenset({"ARRAY_INDEX_WIDTH_TOO_NARROW"}))

    first = _tree_limits(path, rule_selection=only, store_path=store, use_cache=True)
    second = _tree_limits(path, rule_selection=only, store_path=store, use_cache=True)

    assert len(first) == 1
    assert second == first


def test_a_second_run_from_the_store_reports_the_same_limit(tmp_path: Path) -> None:
    store = tmp_path / "store.sqlite"
    top = _top(CAP + 1, "#(.W(i + 1))")

    first = _limits(tmp_path / "files", top, store_path=store, use_cache=True)
    second = _limits(tmp_path / "files", top, store_path=store, use_cache=True)

    assert len(first) == 1
    assert second == first


def test_a_run_that_asks_only_for_the_limits_report_walks_the_whole_set_case(tmp_path: Path) -> None:
    selection = RuleSelection(enabled_codes=frozenset({"MISSING_TIMESCALE_DIRECTIVE"}))  # no rule of it judges a site

    assert len(_limits(tmp_path, _top(CAP + 1, "#(.W(i + 1))"), rule_selection=selection, needs=frozenset({AnalysisNeed.ANALYSIS_LIMITS}))) == 1
