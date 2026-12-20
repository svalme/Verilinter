"""A module with sites to judge and no elaborated instance is listed once in the limits report, so the gap is not a silent skip.

A module that no instantiation reaches is a top and is elaborated. A module instantiated only where the design does not elaborate
the instantiation (a generate branch the parameters switch off, or a module that is itself not elaborated) is not a top and has no
instance. The limits report says that the rules which judge each instance did not check it. It is not a finding.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.elaboration.combos.model import Combination, ModuleCombinations, ModuleCombosRecord
from src.pkg.elaboration.limits.not_elaborated_modules import not_elaborated_modules, unbuilt_modules, unelaborated_modules
from src.pkg.pipeline.engine import LintPipeline, analyze
from src.pkg.source_keys.keys import ModuleKey, SourceKey
from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from src.pkg.vocabulary.findings.rule_selection import RuleSelection
from src.pkg.vocabulary.runs.analysis_need import AnalysisNeed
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


def _notices(text: str, tmp_path: Path, selection: RuleSelection | None = None, **options) -> list[tuple]:
    path = tmp_path / "design.sv"
    path.write_text(text, encoding="utf-8")
    result = analyze([path], jobs=1, rule_selection=selection, **options)
    return list(result.limits.unelaborated_modules)


def test_a_module_instantiated_only_in_a_branch_the_design_does_not_select_is_reported(tmp_path: Path) -> None:
    found = _notices(CHILD + LIVE + _holder("0"), tmp_path, use_cache=False)

    assert [(name, line) for name, _, line, _, _ in found] == [("dead", 1)]


def test_the_gap_is_in_the_limits_and_not_among_the_findings(tmp_path: Path) -> None:
    path = tmp_path / "design.sv"
    path.write_text(CHILD + LIVE + _holder("0"), encoding="utf-8")

    result = analyze([path], jobs=1, use_cache=False)

    assert [name for name, *_ in result.limits.unelaborated_modules] == ["dead"]
    assert not any("ELABORATED" in d["code"] for d in result.diagnostics)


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

    assert sorted(name for name, *_ in found) == ["dead", "middle"]


def test_a_module_with_no_site_to_judge_is_not_reported(tmp_path: Path) -> None:
    quiet = "module dead(input logic a, output logic b);\nendmodule\n"
    text = quiet + "module top(input logic a, output logic b);\n  if (1'b0) begin : g\n    dead u(.a(a), .b(b));\n  end else begin : h\n    assign b = a;\n  end\nendmodule\n"

    assert _notices(text, tmp_path, use_cache=False) == []


def test_a_run_that_asks_only_for_the_limits_report_lists_it(tmp_path: Path) -> None:
    selection = RuleSelection(enabled_codes=frozenset({"MISSING_TIMESCALE_DIRECTIVE"}))  # no rule of it judges a site

    assert len(_notices(CHILD + LIVE + _holder("0"), tmp_path, selection, use_cache=False, needs=frozenset({AnalysisNeed.ANALYSIS_LIMITS}))) == 1


def test_the_gap_follows_the_design_through_the_stored_set(tmp_path: Path) -> None:
    store = tmp_path / "store.db"
    path = tmp_path / "design.sv"
    path.write_text(CHILD + LIVE + _holder("0"), encoding="utf-8")

    def run() -> list[tuple]:
        return list(analyze([path], jobs=1, store_path=store).limits.unelaborated_modules)

    first, replayed = run(), run()
    path.write_text(CHILD + LIVE + _holder("1"), encoding="utf-8")

    assert len(first) == len(replayed) == 1
    assert run() == []


def test_the_in_memory_analysis_lists_it_as_the_analysis_of_files_does() -> None:
    text = CHILD + LIVE + _holder("0")

    result = LintPipeline().analyze_trees([("design.sv", parse_text(text, name="design.sv"))], allow_parse_errors=True, assignment_sources={"design.sv": text})

    assert [(file, line) for _, file, line, _, _ in result.limits.unelaborated_modules] == [("design.sv", 1)]


def test_the_gap_names_the_file_that_declares_the_module(tmp_path: Path) -> None:
    child, rest = tmp_path / "child.sv", tmp_path / "rest.sv"
    child.write_text(CHILD, encoding="utf-8")
    rest.write_text(LIVE + _holder("0"), encoding="utf-8")

    found = analyze([child, rest], jobs=1, use_cache=False).limits.unelaborated_modules

    assert [Path(file).name for _, file, _, _, _ in found] == ["child.sv"]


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

    assert not_elaborated_modules([key], {}, ConstantUnknownReason.NO_INSTANCE) == {("m", "f.sv", 1, 1, ConstantUnknownReason.NO_INSTANCE)}


def test_a_module_with_a_known_declaration_is_written_where_it_is_declared() -> None:
    key = _key("m")

    assert not_elaborated_modules([key], {("f.sv", "m"): (7, 3)}, ConstantUnknownReason.NO_INSTANCE) == {
        ("m", "f.sv", 7, 3, ConstantUnknownReason.NO_INSTANCE)
    }


UNBUILDABLE = """module nd #(parameter int W, parameter int S = 9) (input logic [W-1:0] a_i, output logic [W-1:0] y_o);
  assign y_o = a_i << S;
endmodule
"""

DEFAULTED = UNBUILDABLE.replace("parameter int W,", "parameter int W = 4,")

INSTANTIATED = UNBUILDABLE + """module top_nd (input logic [3:0] a_i, output logic [3:0] y_o);
  nd #(.W(4)) u (.a_i(a_i), .y_o(y_o));
endmodule
"""

BRANCH_ONLY = """module holder #(parameter bit EN = 1'b0) (input logic [3:0] a_i, output logic [3:0] y_o);
  if (EN) begin : g_on
    assign y_o = a_i << 9;
  end else begin : g_off
    assign y_o = a_i;
  end
endmodule
"""


def _result(text: str, tmp_path: Path):
    path = tmp_path / "design.sv"
    path.write_text(text, encoding="utf-8")
    return analyze([path], jobs=1, use_cache=False).limits


def test_a_module_with_a_parameter_that_has_no_default_and_no_instance_is_listed_with_that_reason(tmp_path: Path) -> None:
    limits = _result(UNBUILDABLE, tmp_path)

    assert [(name, reason) for name, _, _, _, reason in limits.unelaborated_modules] == [("nd", ConstantUnknownReason.NO_INSTANCE)]


def test_the_sites_of_a_module_that_was_never_built_are_not_counted_as_places_not_checked(tmp_path: Path) -> None:
    assert _result(UNBUILDABLE, tmp_path).skipped_places == ()


def test_the_same_module_with_a_default_is_elaborated_as_a_top_and_not_listed(tmp_path: Path) -> None:
    limits = _result(DEFAULTED, tmp_path)

    assert limits.unelaborated_modules == () and limits.skipped_places == ()


def test_the_same_module_with_an_instance_that_gives_the_parameter_is_not_listed(tmp_path: Path) -> None:
    limits = _result(INSTANTIATED, tmp_path)

    assert limits.unelaborated_modules == () and limits.skipped_places == ()


def test_sites_in_a_branch_the_parameters_switch_off_stay_places_not_checked_and_the_module_is_not_listed(tmp_path: Path) -> None:
    limits = _result(BRANCH_ONLY, tmp_path)

    assert limits.unelaborated_modules == ()
    assert [(module, line) for module, _, line in limits.skipped_places] == [("holder", 3)]


def test_a_module_instantiated_only_in_a_switched_off_branch_keeps_its_own_reason(tmp_path: Path) -> None:
    found = _notices(CHILD + LIVE + _holder("0"), tmp_path, use_cache=False)

    assert [reason for *_, reason in found] == [ConstantUnknownReason.NO_ELABORATED_INSTANCE]


def _combination(*params: tuple[str, str], built: bool = False) -> Combination:
    return Combination(params=tuple(params), scopes={"": {}} if built else {})


def test_a_module_whose_every_combination_has_an_unset_parameter_was_never_built() -> None:
    assert ModuleCombinations(combinations=[_combination(("W", "<unset>"), ("S", "<unset>"))]).never_built


def test_a_module_with_an_unset_parameter_whose_body_was_built_was_built() -> None:
    assert not ModuleCombinations(combinations=[_combination(("W", "32'd4"), ("Zero", "<unset>"), built=True)]).never_built


def test_a_module_with_one_built_combination_was_built() -> None:
    found = ModuleCombinations(combinations=[_combination(("W", "<unset>")), _combination(("W", "32'd4"))])

    assert not found.never_built


def test_a_module_with_no_combination_is_not_said_to_be_never_built() -> None:
    assert not ModuleCombinations().never_built


def test_only_a_module_never_built_is_returned_as_unbuilt() -> None:
    record = ModuleCombosRecord()
    record.modules[_key("nd")] = ModuleCombinations(combinations=[_combination(("W", "<unset>"))])
    record.modules[_key("ok")] = ModuleCombinations(combinations=[_combination(("W", "32'd4"))])

    assert unbuilt_modules([_key("nd"), _key("ok"), _key("absent"), None], record) == {_key("nd")}
