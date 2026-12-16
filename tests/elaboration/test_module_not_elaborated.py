"""A module with sites to judge and no elaborated instance is reported once, so the gap is not a silent skip.

A module that no instantiation reaches is a top and is elaborated. A module instantiated only where the design does not elaborate
the instantiation (a generate branch the parameters switch off, or a module that is itself not elaborated) is not a top and has no
instance. `MODULE_NOT_ELABORATED` says that the rules which judge each instance did not check it.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.elaboration.module_combos import ModuleCombinations, ModuleCombosRecord
from src.pkg.elaboration.not_elaborated_diagnostics import (
    MODULE_NOT_ELABORATED_CODE,
    not_elaborated_modules,
    unelaborated_modules,
)
from src.pkg.engine import LintPipeline, analyze
from src.pkg.source_keys.keys import ModuleKey, SourceKey
from src.pkg.vocabulary.findings.rule_selection import RuleSelection
from tests.support.lint_harness import parse_text

CHILD = "module dead(input logic [7:0] a, output logic [3:0] b);\n  assign b = a;\nendmodule\n"
LIVE = "module live(input logic [7:0] a, output logic [3:0] b);\n  assign b = a;\nendmodule\n"


def _holder(enabled: str) -> str:
    return (
        f"module inner(input logic [7:0] a, output logic [3:0] b, output logic [3:0] c);\n  localparam bit EN = 1'b{enabled};\n"
        "  if (EN) begin : g\n    dead u(.a(a), .b(b));\n  end else begin : h\n    assign b = a[3:0];\n  end\n"
        "  live l(.a(a), .b(c));\nendmodule\n"
        "module top(input logic [7:0] a, output logic [3:0] b, output logic [3:0] c);\n  inner i(.a(a), .b(b), .c(c));\nendmodule\n"
    )


def _notices(text: str, tmp_path: Path, selection: RuleSelection | None = None, **options) -> list[dict]:
    path = tmp_path / "design.sv"
    path.write_text(text, encoding="utf-8")
    result = analyze([path], jobs=1, rule_selection=selection, **options)
    return [d for d in result.diagnostics if d["code"] == MODULE_NOT_ELABORATED_CODE]


def test_a_module_instantiated_only_in_a_branch_the_design_does_not_select_is_reported(tmp_path: Path) -> None:
    found = _notices(CHILD + LIVE + _holder("0"), tmp_path, use_cache=False)

    assert [(d["line"], "'dead'" in d["message"]) for d in found] == [(1, True)]


def test_the_notice_makes_an_analysis_limit_claim_not_a_defect_claim(tmp_path: Path) -> None:
    (found,) = _notices(CHILD + LIVE + _holder("0"), tmp_path, use_cache=False)

    assert (found["category"], found["confidence"], found["severity"]) == ("analysis_limits", "analysis_limit", "warning")


def test_the_same_module_in_a_branch_the_design_selects_is_not_reported(tmp_path: Path) -> None:
    assert _notices(CHILD + LIVE + _holder("1"), tmp_path, use_cache=False) == []


def test_a_module_nobody_instantiates_is_a_top_and_is_not_reported(tmp_path: Path) -> None:
    assert _notices(CHILD + LIVE, tmp_path, use_cache=False) == []


def test_a_module_instantiated_only_by_a_module_that_is_not_elaborated_is_reported_too(tmp_path: Path) -> None:
    text = (
        CHILD + "module middle(input logic [7:0] a, output logic [3:0] b);\n  dead d(.a(a), .b(b));\nendmodule\n"
        + "module top(input logic [7:0] a, output logic [3:0] b);\n  if (1'b0) begin : g\n    middle m(.a(a), .b(b));\n  end else begin : h\n    assign b = a[3:0];\n  end\nendmodule\n"
    )

    found = _notices(text, tmp_path, use_cache=False)

    assert sorted(d["message"].split("'")[1] for d in found) == ["dead", "middle"]


def test_a_module_with_no_site_to_judge_is_not_reported(tmp_path: Path) -> None:
    quiet = "module dead(input logic a, output logic b);\nendmodule\n"
    text = quiet + "module top(input logic a, output logic b);\n  if (1'b0) begin : g\n    dead u(.a(a), .b(b));\n  end else begin : h\n    assign b = a;\n  end\nendmodule\n"

    assert _notices(text, tmp_path, use_cache=False) == []


def test_a_selection_that_names_only_the_notice_reports_it(tmp_path: Path) -> None:
    selection = RuleSelection(enabled_codes=frozenset({MODULE_NOT_ELABORATED_CODE}))

    assert len(_notices(CHILD + LIVE + _holder("0"), tmp_path, selection, use_cache=False)) == 1


def test_the_notice_follows_the_design_through_the_stored_set(tmp_path: Path) -> None:
    store = tmp_path / "store.db"
    path = tmp_path / "design.sv"
    path.write_text(CHILD + LIVE + _holder("0"), encoding="utf-8")

    def run() -> list[dict]:
        return [d for d in analyze([path], jobs=1, store_path=store).diagnostics if d["code"] == MODULE_NOT_ELABORATED_CODE]

    first, replayed = run(), run()
    path.write_text(CHILD + LIVE + _holder("1"), encoding="utf-8")

    assert len(first) == len(replayed) == 1
    assert run() == []


def test_the_in_memory_analysis_reports_it_as_the_analysis_of_files_does() -> None:
    text = CHILD + LIVE + _holder("0")

    result = LintPipeline().analyze_trees([("design.sv", parse_text(text, name="design.sv"))], allow_parse_errors=True, assignment_sources={"design.sv": text})

    found = [d for d in result.diagnostics if d["code"] == MODULE_NOT_ELABORATED_CODE]
    assert [(d["file"], d["line"]) for d in found] == [("design.sv", 1)]


def test_the_notice_sits_in_the_file_that_declares_the_module(tmp_path: Path) -> None:
    child, rest = tmp_path / "child.sv", tmp_path / "rest.sv"
    child.write_text(CHILD, encoding="utf-8")
    rest.write_text(LIVE + _holder("0"), encoding="utf-8")

    found = [d for d in analyze([child, rest], jobs=1, use_cache=False).diagnostics if d["code"] == MODULE_NOT_ELABORATED_CODE]

    assert [Path(d["file"]).name for d in found] == ["child.sv"]


def _key(name: str) -> ModuleKey:
    return ModuleKey(name, SourceKey("f.sv", 0, 1))


def test_a_record_with_no_elaborated_module_says_nothing_about_any_one_module() -> None:
    assert unelaborated_modules([_key("m")], ModuleCombosRecord()) == set()


def test_a_module_the_record_holds_is_elaborated() -> None:
    record = ModuleCombosRecord()
    record.modules[_key("kept")] = ModuleCombinations()

    assert unelaborated_modules([_key("kept"), _key("lost"), None], record) == {_key("lost")}


def test_a_module_with_no_known_declaration_is_written_at_the_start_of_its_file() -> None:
    key = _key("m")

    assert not_elaborated_modules([key], {}) == {("m", "f.sv", 1, 1)}


def test_a_module_with_a_known_declaration_is_written_where_it_is_declared() -> None:
    key = _key("m")

    assert not_elaborated_modules([key], {("f.sv", "m"): (7, 3)}) == {("m", "f.sv", 7, 3)}
