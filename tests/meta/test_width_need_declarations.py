"""The rules that read a width record declare it, and the engine builds a record only for a selection that has one.

`needs_file_widths` marks the rules that read the widths slang gives the expressions of their own file;
`needs_connection_widths` marks the rules that read the widths of the port connections of every elaborated instance. A rule
that reads a record without declaring it stops the analysis (`UndeclaredRecordRead`) when it is enabled alone, and the
slow test below finds it by running every rule alone on all its breadth cases and comparing with the run of every rule."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.elaboration.limit_diagnostics import limit_diagnostics
from src.pkg.engine import analyze
from src.pkg.rules.records_needed import records_needed
from src.pkg.rules.register_rules import module_rule_runner, rule_runner, symbol_rule_runner
from src.pkg.vocabulary.findings.rule_selection import RuleSelection
from src.pkg.semantic.scope import WIDTH_RECORD_SKIPPED, UndeclaredRecordRead
from tests.support.breadth_catalog import BREADTH_ROOT, parse_breadth_cases

pytestmark = pytest.mark.meta

FILE_WIDTH_RULES = {
    "ARRAY_INDEX_WIDTH_TOO_NARROW",
    "COMPARISON_ALWAYS_CONSTANT",
    "COMPARISON_SIGNEDNESS_MISMATCH",
    "COMPARISON_WIDTH_MISMATCH",
}
ASSIGNMENT_JUDGMENT_RULES = {
    "ARITHMETIC_RESULT_TRUNCATION",
    "ASSIGNMENT_SIGNEDNESS_MISMATCH",
    "ASSIGNMENT_TRUNCATION",
    "ASSIGNMENT_WIDTH_MISMATCH",
    "FULL_PARALLEL_CASE_NOT_HELD",
    "SHIFT_AMOUNT_OUT_OF_RANGE",
}
CONNECTION_WIDTH_RULES = {"PORT_CONNECTION_WIDTH_MISMATCH", "PORT_CONNECTION_WIDTH_UNKNOWN"}


def _all_rules() -> list:
    return [*rule_runner.rules_for(None), *symbol_rule_runner.rules_for(None), *module_rule_runner.rules_for(None)]


def _need(selection: RuleSelection | None, report_kind: str | None = None) -> tuple[bool, bool]:
    return records_needed(selection, rule_runner, symbol_rule_runner, module_rule_runner, report_kind)


def test_the_rules_that_declare_a_width_need_are_the_ones_audited() -> None:
    declared_file = {rule.code for rule in _all_rules() if rule.needs_file_widths}
    declared_connection = {rule.code for rule in _all_rules() if rule.needs_connection_widths}

    assert declared_file == FILE_WIDTH_RULES
    assert {rule.code for rule in _all_rules() if rule.needs_assignment_judgments} == ASSIGNMENT_JUDGMENT_RULES
    assert declared_connection == CONNECTION_WIDTH_RULES
    assert declared_file.isdisjoint(declared_connection)


def test_every_enabled_rule_gives_both_records_and_a_selection_without_a_width_rule_gives_none() -> None:
    assert _need(None) == (True, True)
    assert _need(RuleSelection(enabled_codes=frozenset({"CLOCK_SIGNAL_NAMING"}))) == (False, False)
    assert _need(RuleSelection(enabled_codes=frozenset({"ARRAY_INDEX_WIDTH_TOO_NARROW"}))) == (True, False)
    assert _need(RuleSelection(enabled_codes=frozenset({"ASSIGNMENT_WIDTH_MISMATCH"}))) == (False, False)
    assert _need(RuleSelection(enabled_codes=frozenset({"PORT_CONNECTION_WIDTH_MISMATCH"}))) == (False, True)
    assert _need(RuleSelection(enabled_codes=frozenset({"PORT_CONNECTION_SIGNEDNESS_MISMATCH"}))) == (False, False)


def test_the_profile_without_a_port_connection_width_rule_leaves_the_whole_set_record_out() -> None:
    assert _need(RuleSelection(enabled_profiles=frozenset({"legacy_verilog"}))) == (True, False)
    assert _need(RuleSelection(enabled_profiles=frozenset({"rtl_strict"}))) == (True, True)


def test_the_elaboration_limit_and_the_connection_report_ask_for_their_records() -> None:
    naming = frozenset({"CLOCK_SIGNAL_NAMING"})

    assert _need(RuleSelection(enabled_codes=naming | {"ELABORATION_LIMIT"})) == (True, True)
    assert _need(RuleSelection(enabled_codes=naming), report_kind="connections") == (False, True)


def test_a_width_read_through_a_skipped_record_stops_the_analysis() -> None:
    with pytest.raises(UndeclaredRecordRead, match="needs_file_widths"):
        WIDTH_RECORD_SKIPPED.widths_for(object(), object())
    with pytest.raises(UndeclaredRecordRead, match="needs_file_widths"):
        WIDTH_RECORD_SKIPPED.is_macro_expansion(object(), object())
    assert limit_diagnostics(WIDTH_RECORD_SKIPPED, "a.sv") == []


def test_a_rule_that_reads_widths_without_declaring_it_is_found_when_it_runs_alone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rule = next(r for r in rule_runner.rules_for(None) if r.code == "ARRAY_INDEX_WIDTH_TOO_NARROW")
    monkeypatch.setattr(type(rule), "needs_file_widths", False)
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
