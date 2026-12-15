"""The rules that read a width record or the assignment judgments declare it, and the engine builds one only for a selection that has such a rule.

`needs_connection_widths` marks the rules that read the widths of the port connections of every elaborated instance;
`needs_assignment_judgments` marks the rules judged from the sites of the whole set. A rule that reads one without declaring it
stops the analysis (`UndeclaredRecordRead`) when it is enabled alone, and the slow test below finds it by running every rule alone
on all its breadth cases and comparing with the run of every rule."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.rules.records_needed import connection_records_needed
from src.pkg.rules.register_rules import module_rule_runner, rule_runner, symbol_rule_runner
from src.pkg.vocabulary.findings.rule_selection import RuleSelection
from tests.support.breadth_catalog import BREADTH_ROOT, parse_breadth_cases
from src.pkg.engine import analyze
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
    "CASE_OVERLAPPING_ITEMS",
    "FULL_PARALLEL_CASE_NOT_HELD",
    "SHIFT_AMOUNT_OUT_OF_RANGE",
    "PORT_CONNECTION_WIDTH_MISMATCH",
    "PORT_CONNECTION_SIGNEDNESS_MISMATCH",
    "PORT_CONNECTION_ARITHMETIC_TRUNCATION",
    "IMPLICIT_PORT_TYPE_MISMATCH",
    "PORT_CONNECTION_WIDTH_UNKNOWN",
}
CONNECTION_WIDTH_RULES: set[str] = set()


def _all_rules() -> list:
    return [*rule_runner.rules_for(None), *symbol_rule_runner.rules_for(None), *module_rule_runner.rules_for(None)]


def _need(selection: RuleSelection | None, report_kind: str | None = None) -> bool:
    return connection_records_needed(selection, rule_runner, symbol_rule_runner, module_rule_runner, report_kind)


def test_the_rules_that_declare_a_width_need_are_the_ones_audited() -> None:
    declared_connection = {rule.code for rule in _all_rules() if rule.needs_connection_widths}

    assert {rule.code for rule in _all_rules() if rule.needs_assignment_judgments} == ASSIGNMENT_JUDGMENT_RULES
    assert declared_connection == CONNECTION_WIDTH_RULES


def test_no_rule_declares_a_need_for_the_connection_record_so_a_selection_gives_none() -> None:
    assert _need(None) is False
    assert _need(RuleSelection(enabled_codes=frozenset({"CLOCK_SIGNAL_NAMING"}))) is False
    assert _need(RuleSelection(enabled_codes=frozenset({"ARRAY_INDEX_WIDTH_TOO_NARROW"}))) is False
    assert _need(RuleSelection(enabled_codes=frozenset({"ASSIGNMENT_WIDTH_MISMATCH"}))) is False
    assert _need(RuleSelection(enabled_codes=frozenset({"PORT_CONNECTION_WIDTH_MISMATCH"}))) is False
    assert _need(RuleSelection(enabled_codes=frozenset({"PORT_CONNECTION_SIGNEDNESS_MISMATCH"}))) is False


def test_no_profile_asks_for_the_whole_set_connection_record() -> None:
    assert _need(RuleSelection(enabled_profiles=frozenset({"legacy_verilog"}))) is False
    assert _need(RuleSelection(enabled_profiles=frozenset({"rtl_strict"}))) is False


def test_the_elaboration_limit_and_the_connection_report_ask_for_the_connection_record() -> None:
    naming = frozenset({"CLOCK_SIGNAL_NAMING"})

    assert _need(RuleSelection(enabled_codes=naming | {"ELABORATION_LIMIT"})) is True
    assert _need(RuleSelection(enabled_codes=naming), report_kind="connections") is True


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
