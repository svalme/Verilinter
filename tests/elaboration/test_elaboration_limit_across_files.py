"""A module past the body cap is reported when only the walk of the whole file set reaches the cap.

The record of one file walks that file's modules; the whole-set record walks every file together. A module that another
file instantiates with many width-affecting parameter values reaches the cap in the whole set alone, and its warning
has to come from that record. The cap is lowered for the tests so a run takes a moment.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.elaboration import width_walker
from src.pkg.elaboration.limit_diagnostics import ELABORATION_LIMIT_CODE, whole_set_limit_diagnostics
from src.pkg.elaboration.width_payload import from_payload, to_payload
from src.pkg.elaboration.elaborated_widths import ElaboratedWidths, _normal_path
from src.pkg.engine import analyze
from src.pkg.vocabulary.findings.rule_selection import RuleSelection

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


def _limits(root: Path, top: str, child: str = CHILD, **options) -> list[dict]:
    root.mkdir(parents=True, exist_ok=True)
    (root / "a_top.sv").write_bytes(top.encode("utf-8"))
    (root / "b_child.sv").write_bytes(child.encode("utf-8"))
    result = analyze([root / "a_top.sv", root / "b_child.sv"], jobs=1, **{"use_cache": False, **options})
    return [d for d in result.diagnostics if d["code"] == ELABORATION_LIMIT_CODE]


@pytest.fixture(autouse=True)
def small_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", CAP)


def test_a_module_instantiated_from_another_file_with_more_widths_than_the_cap_is_reported_once(tmp_path: Path) -> None:
    limits = _limits(tmp_path, _top(CAP + 1, "#(.W(i + 1))"))

    assert len(limits) == 1
    assert limits[0]["file"].endswith("b_child.sv")
    assert limits[0]["line"] == 1  # the line of the module declaration
    assert f"more than {CAP} distinct" in limits[0]["message"] and "'t'" in limits[0]["message"]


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


def _tree_limits(path: Path, **options) -> list[dict]:
    result = analyze([path], jobs=1, **{"use_cache": False, **options})
    return [d for d in result.diagnostics if d["code"] == ELABORATION_LIMIT_CODE]


def test_a_module_that_reaches_the_cap_is_reported_once_whichever_rules_are_selected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "tree.sv"
    path.write_bytes(TREE.encode("utf-8"))
    judged_only = _tree_limits(path, rule_selection=RuleSelection(enabled_codes=frozenset({"ARRAY_INDEX_WIDTH_TOO_NARROW"})))
    both = _tree_limits(path)

    assert len(judged_only) == 1  # a selection of rules judged from the combinations does not skip a capped module silently
    assert judged_only == both


def test_the_warning_of_a_selection_of_judged_rules_comes_back_from_the_store(tmp_path: Path) -> None:
    path = tmp_path / "tree.sv"
    path.write_bytes(TREE.encode("utf-8"))
    store = tmp_path / "store.sqlite"
    only = RuleSelection(enabled_codes=frozenset({"ARRAY_INDEX_WIDTH_TOO_NARROW"}))

    first = _tree_limits(path, rule_selection=only, store_path=store, use_cache=True)
    second = _tree_limits(path, rule_selection=only, store_path=store, use_cache=True)

    assert len(first) == 1
    assert second == first


def test_a_second_run_from_the_store_reports_the_same_warning(tmp_path: Path) -> None:
    store = tmp_path / "store.sqlite"
    top = _top(CAP + 1, "#(.W(i + 1))")

    first = _limits(tmp_path / "files", top, store_path=store, use_cache=True)
    second = _limits(tmp_path / "files", top, store_path=store, use_cache=True)

    assert len(first) == 1
    assert second == first


def test_a_selection_that_names_only_the_limit_reports_the_whole_set_case(tmp_path: Path) -> None:
    selection = RuleSelection(enabled_codes=frozenset({ELABORATION_LIMIT_CODE}))

    assert len(_limits(tmp_path, _top(CAP + 1, "#(.W(i + 1))"), rule_selection=selection)) == 1


def test_the_whole_set_warnings_leave_out_a_module_the_per_file_record_already_named(tmp_path: Path) -> None:
    child, other = str(tmp_path / "b_child.sv"), str(tmp_path / "c_other.sv")
    record = ElaboratedWidths()
    record.add_limited_module("t", _normal_path(child), 1, 8)
    record.add_limited_module("u", _normal_path(other), 4, 8)
    reported = [
        {"code": ELABORATION_LIMIT_CODE, "file": child, "line": 1, "col": 8},
        {"code": "OTHER_CODE", "file": other, "line": 4, "col": 8},
    ]

    found = whole_set_limit_diagnostics(record, [child, other], reported)

    assert [(d["file"], d["line"]) for d in found] == [(other, 4)]


def test_the_stored_record_keeps_the_modules_that_reached_the_cap() -> None:
    record = ElaboratedWidths()
    record.add_limited_module("t", "b_child.sv", 1, 8)

    assert from_payload(to_payload(record)).limited_modules == {("t", "b_child.sv", 1, 8)}
