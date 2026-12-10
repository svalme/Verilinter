"""A run builds a width record only for a selection that has a rule reading it, and gives the same findings either way."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis_store import AnalysisStore
from src.pkg.engine import analyze
from src.pkg.vocabulary.findings.rule_selection import RuleSelection
from tests.pipeline.test_pass_counts import _write
from tests.support.pass_counting import count_calls

RECORD_COUNTS = ["file_width_record.py:file_width_record", "width_walker.py:build_from_trees"]
FILE_WIDTH_RULE = RuleSelection(enabled_codes=frozenset({"ARRAY_INDEX_WIDTH_TOO_NARROW"}))
ASSIGNMENT_RULE = RuleSelection(enabled_codes=frozenset({"ASSIGNMENT_WIDTH_MISMATCH"}))
CONNECTION_WIDTH_RULE = RuleSelection(enabled_codes=frozenset({"PORT_CONNECTION_WIDTH_MISMATCH"}))
NAMING_RULE = RuleSelection(enabled_codes=frozenset({"CLOCK_SIGNAL_NAMING"}))


def _counts(root: Path, **options) -> dict[str, int]:
    paths = _write(root, leaf_instances=2, tops=2)  # five files
    return count_calls(lambda: analyze(paths, jobs=1, use_cache=False, **options), RECORD_COUNTS)


def test_a_selection_without_a_width_rule_builds_neither_record(tmp_path: Path) -> None:
    counts = _counts(tmp_path, rule_selection=NAMING_RULE)

    assert counts == {"file_width_record.py:file_width_record": 0, "width_walker.py:build_from_trees": 0}


def test_a_rule_that_reads_the_widths_of_its_file_builds_one_record_per_file_and_no_whole_set_record(tmp_path: Path) -> None:
    counts = _counts(tmp_path, rule_selection=FILE_WIDTH_RULE)

    assert counts == {"file_width_record.py:file_width_record": 5, "width_walker.py:build_from_trees": 5}


def test_an_assignment_rule_compiles_the_set_once_to_judge_its_sites(tmp_path: Path) -> None:
    counts = _counts(tmp_path, rule_selection=ASSIGNMENT_RULE)

    # no record of a file, and the one compilation of the set that judges the assignment sites; it makes no connection record for the run
    assert counts == {"file_width_record.py:file_width_record": 0, "width_walker.py:build_from_trees": 1}


def test_a_rule_that_reads_the_widths_of_the_connections_builds_the_whole_set_record_only(tmp_path: Path) -> None:
    counts = _counts(tmp_path, rule_selection=CONNECTION_WIDTH_RULE)

    assert counts == {"file_width_record.py:file_width_record": 0, "width_walker.py:build_from_trees": 1}


def test_every_rule_builds_both_records(tmp_path: Path) -> None:
    counts = _counts(tmp_path)

    assert counts == {"file_width_record.py:file_width_record": 5, "width_walker.py:build_from_trees": 6}


LIMIT_ONLY = RuleSelection(enabled_codes=frozenset({"ELABORATION_LIMIT"}))


def test_a_selection_that_names_the_elaboration_limit_builds_both_records_because_either_can_reach_the_cap(tmp_path: Path) -> None:
    counts = _counts(tmp_path, rule_selection=LIMIT_ONLY)

    assert counts == {"file_width_record.py:file_width_record": 5, "width_walker.py:build_from_trees": 6}


def test_the_profile_without_a_connection_width_rule_compiles_the_set_once_for_the_assignment_rules(tmp_path: Path) -> None:
    counts = _counts(tmp_path, rule_profile="legacy_verilog")

    # the five files, and the one compilation of the set that the assignment rules judge their sites against
    assert counts == {"file_width_record.py:file_width_record": 5, "width_walker.py:build_from_trees": 6}


def test_the_connection_report_builds_the_whole_set_record_whatever_rules_are_on(tmp_path: Path) -> None:
    counts = _counts(tmp_path, rule_selection=NAMING_RULE, report_kind="connections")

    assert counts == {"file_width_record.py:file_width_record": 0, "width_walker.py:build_from_trees": 1}


def test_the_work_does_not_grow_with_the_files_when_no_rule_reads_a_width(tmp_path: Path) -> None:
    few = count_calls(lambda: analyze(_write(tmp_path / "few", 1, 1), jobs=1, use_cache=False, rule_selection=NAMING_RULE), RECORD_COUNTS)
    many = count_calls(lambda: analyze(_write(tmp_path / "many", 6, 6), jobs=1, use_cache=False, rule_selection=NAMING_RULE), RECORD_COUNTS)

    assert few == many == {"file_width_record.py:file_width_record": 0, "width_walker.py:build_from_trees": 0}


WIDTH_DESIGN = """
module top(input logic [3:0] a, output logic [7:0] y, output logic [2:0] z);
  assign y = a;
  assign z = a + 4'd1;
endmodule
"""


def _findings(result, code: str) -> list[tuple]:
    return sorted((d["line"], d["col"], d["message"]) for d in result.diagnostics if d["code"] == code)


def test_a_width_rule_alone_gives_the_findings_it_gives_with_every_rule_on(tmp_path: Path) -> None:
    path = tmp_path / "w.sv"
    path.write_bytes(WIDTH_DESIGN.encode("utf-8"))

    alone = analyze([path], jobs=1, use_cache=False, rule_selection=ASSIGNMENT_RULE)
    everything = analyze([path], jobs=1, use_cache=False)

    assert _findings(alone, "ASSIGNMENT_WIDTH_MISMATCH") == _findings(everything, "ASSIGNMENT_WIDTH_MISMATCH") != []


def test_a_result_stored_without_a_width_record_is_not_read_by_a_run_that_needs_it(tmp_path: Path) -> None:
    path = tmp_path / "w.sv"
    path.write_bytes(WIDTH_DESIGN.encode("utf-8"))
    store = tmp_path / "store.sqlite"
    cold = analyze([path], jobs=1, use_cache=False, rule_selection=ASSIGNMENT_RULE)

    analyze([path], jobs=1, store_path=store, rule_selection=NAMING_RULE)
    first = analyze([path], jobs=1, store_path=store, rule_selection=ASSIGNMENT_RULE)
    second = analyze([path], jobs=1, store_path=store, rule_selection=ASSIGNMENT_RULE)

    assert first.cache_stats == {"hits": 0, "misses": 1}
    assert second.cache_stats == {"hits": 1, "misses": 0}
    assert _findings(first, "ASSIGNMENT_WIDTH_MISMATCH") == _findings(second, "ASSIGNMENT_WIDTH_MISMATCH") == _findings(cold, "ASSIGNMENT_WIDTH_MISMATCH")


def test_an_edit_of_a_package_file_does_not_invalidate_files_when_no_rule_reads_a_width(tmp_path: Path) -> None:
    package = tmp_path / "pkg.sv"
    user = tmp_path / "user.sv"
    package.write_bytes(b"package p; localparam int W = 4; endpackage\n")
    user.write_bytes(b"import p::*;\nmodule user(input logic [W-1:0] a, output logic y); assign y = a[0]; endmodule\n")
    store = tmp_path / "store.sqlite"
    options = {"jobs": 1, "store_path": store}

    analyze([package, user], rule_selection=NAMING_RULE, **options)
    analyze([package, user], rule_selection=FILE_WIDTH_RULE, **options)
    package.write_bytes(package.read_bytes() + b"// a comment\n")
    naming = analyze([package, user], rule_selection=NAMING_RULE, **options)
    widths = analyze([package, user], rule_selection=FILE_WIDTH_RULE, **options)

    assert naming.cache_stats == {"hits": 1, "misses": 1}  # only the edited package file is analyzed again
    assert widths.cache_stats == {"hits": 0, "misses": 2}  # a width key holds the package contents: every file is
