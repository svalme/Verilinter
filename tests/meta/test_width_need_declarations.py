"""The rules that read the judgments of the width sites declare it, and the engine builds the judgments only for a selection that
has such a rule or that names the elaboration limit.

`needs_assignment_judgments` marks the rules judged from the sites of the whole set. A rule that reads the judgments without
declaring it stops the analysis (`UndeclaredRecordRead`) when it is enabled alone, and the slow test below finds it by running
every rule alone on all its breadth cases and comparing with the run of every rule."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.plan import plan_width_records
from src.pkg.rules.records_needed import assignment_judgments_needed
from src.pkg.rules.register_rules import module_rule_runner, rule_runner, symbol_rule_runner
from src.pkg.vocabulary.findings.rule_selection import RuleSelection
from src.pkg.vocabulary.runs.analysis_need import AnalysisNeed
from tests.support.breadth_catalog import BREADTH_ROOT, parse_breadth_cases
from src.pkg.pipeline.engine import analyze
from src.pkg.semantic.scope import UndeclaredRecordRead

pytestmark = pytest.mark.meta

ASSIGNMENT_JUDGMENT_RULES = {
    "ARITHMETIC_RESULT_TRUNCATION",
    "ARRAY_INDEX_WIDTH_TOO_NARROW",
    "ASSIGNMENT_SIGNEDNESS_MISMATCH",
    "ASSIGNMENT_TRUNCATION",
    "ASSIGNMENT_WIDTH_MISMATCH",
    "COMPARISON_ALWAYS_CONSTANT",
    "COMPARISON_SIGNEDNESS_MISMATCH",
    "COMPARISON_WIDTH_MISMATCH",
    "CONSTANT_INDEX_OUT_OF_RANGE",
    "INDEXED_PART_SELECT_WIDTH",
    "DIVISION_BY_ZERO_CONSTANT",
    "NO_DUPLICATE_CASE_ITEM",
    "NO_DUPLICATE_CASE_GENERATE_ITEM",
    "CASE_ITEM_VALUE_UNKNOWN",
    "CASE_OVERLAPPING_ITEMS",
    "FULL_PARALLEL_CASE_NOT_HELD",
    "SHIFT_AMOUNT_OUT_OF_RANGE",
    "PORT_CONNECTION_WIDTH_MISMATCH",
    "PORT_CONNECTION_SIGNEDNESS_MISMATCH",
    "PORT_CONNECTION_ARITHMETIC_TRUNCATION",
    "IMPLICIT_PORT_TYPE_MISMATCH",
    "PORT_CONNECTION_WIDTH_UNKNOWN",
    "CALL_ARGUMENT_WIDTH_MISMATCH",
    "CALL_ARGUMENT_TRUNCATION",
    "CALL_ARGUMENT_ARITHMETIC_TRUNCATION",
    "CALL_ARGUMENT_SIGNEDNESS_MISMATCH",
}


def _all_rules() -> list:
    return [*rule_runner.rules_for(None), *symbol_rule_runner.rules_for(None), *module_rule_runner.rules_for(None)]


def _need(selection: RuleSelection | None) -> bool:
    return assignment_judgments_needed(selection, rule_runner, symbol_rule_runner, module_rule_runner)


def test_the_rules_that_declare_a_width_need_are_the_ones_audited() -> None:
    assert {rule.code for rule in _all_rules() if rule.needs_assignment_judgments} == ASSIGNMENT_JUDGMENT_RULES


def test_a_selection_of_rules_that_judge_no_site_needs_no_judgments() -> None:
    assert _need(RuleSelection(enabled_codes=frozenset({"CLOCK_SIGNAL_NAMING"}))) is False


def test_a_selection_with_a_site_rule_needs_the_judgments() -> None:
    assert _need(RuleSelection(enabled_codes=frozenset({"ARRAY_INDEX_WIDTH_TOO_NARROW"}))) is True
    assert _need(RuleSelection(enabled_codes=frozenset({"PORT_CONNECTION_WIDTH_MISMATCH"}))) is True
    assert _need(None) is True


def test_the_limits_need_makes_the_plan_record_the_limits_and_judge_the_set() -> None:
    plan = plan_width_records(
        resolved_selection=RuleSelection(enabled_codes=frozenset({"CLOCK_SIGNAL_NAMING"})),
        rule_runner_inst=rule_runner,
        symbol_rule_runner_inst=symbol_rule_runner,
        module_rule_runner_inst=module_rule_runner,
        elaborated_widths=True,
        needs=frozenset({AnalysisNeed.ANALYSIS_LIMITS}),
    )
    without = plan_width_records(
        resolved_selection=RuleSelection(enabled_codes=frozenset({"CLOCK_SIGNAL_NAMING"})),
        rule_runner_inst=rule_runner,
        symbol_rule_runner_inst=symbol_rule_runner,
        module_rule_runner_inst=module_rule_runner,
        elaborated_widths=True,
    )

    assert (plan.report_limit, plan.judge_assignments) == (True, True)
    assert (without.report_limit, without.judge_assignments) == (False, False)


def test_a_rule_that_reads_the_judgments_without_declaring_it_is_found_when_it_runs_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rule = next(r for r in _all_rules() if r.code == "ARRAY_INDEX_WIDTH_TOO_NARROW")
    monkeypatch.setattr(type(rule), "needs_assignment_judgments", False)
    path = tmp_path / "a.sv"
    path.write_bytes(b"module top(input logic [1:0] i, output logic [7:0] y);\n  logic [7:0] mem [0:15];\n  assign y = mem[i];\nendmodule\n")

    with pytest.raises(UndeclaredRecordRead):
        analyze([path], jobs=1, use_cache=False, rule_selection=RuleSelection(enabled_codes=frozenset({"ARRAY_INDEX_WIDTH_TOO_NARROW"})))


def _breadth_files() -> list[Path]:
    return sorted(BREADTH_ROOT.rglob("*.sv"))


@pytest.mark.slow
@pytest.mark.parametrize("path", _breadth_files(), ids=lambda p: p.stem)
def test_a_rule_alone_gives_the_findings_it_gives_with_every_rule_on(tmp_path: Path, path: Path) -> None:
    code = path.stem
    alone_selection = RuleSelection(enabled_codes=frozenset({code}))
    for index, case in enumerate(parse_breadth_cases(path)):
        file = tmp_path / f"case_{index}.sv"
        file.write_bytes(case.source.encode("utf-8"))

        alone = analyze([file], jobs=1, use_cache=False, rule_selection=alone_selection)
        everything = analyze([file], jobs=1, use_cache=False)

        def mine(result) -> list[tuple]:
            return sorted((d["line"], d["col"], d["message"]) for d in result.diagnostics if d["code"] == code)

        assert mine(alone) == mine(everything), case.id
