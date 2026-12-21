"""The report registry and the notes channel: what a report adds to a run, and when the lines of a run are written."""
from __future__ import annotations

import io
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.pkg.cli.notes import Notes, truncation_notes
from src.pkg.cli.reports import build_reports, report_named
from src.pkg.cli.run import main
from src.pkg.elaboration.limits.analysis_limits import AnalysisLimits
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from src.pkg.vocabulary.runs.analysis_need import AnalysisNeed

TRUNCATION = {"reason": "depth", "query_name": "walk", "file": "a.sv", "line": 3, "col": 4, "depth": 9, "limit": 8}
LIMITS = AnalysisLimits(unelaborated_modules=(("dead", "a.sv", 1, 8, ConstantUnknownReason.NO_ELABORATED_INSTANCE),))


def _fake(limits: AnalysisLimits = AnalysisLimits(), truncations: tuple = ()) -> SimpleNamespace:
    return SimpleNamespace(diagnostics=[], truncations=list(truncations), limits=limits, symbol_table=SymbolTable(), suppressed_by_baseline=0)


def _run(tmp_path: Path, capsys, args: list[str], analysis: SimpleNamespace) -> tuple[str, str, dict]:
    source = tmp_path / "a.sv"
    source.write_text("module a; endmodule\n", encoding="utf-8")
    seen: dict = {}

    def analyze(paths, **options):
        seen.update(options)
        return analysis

    code = main([*args, str(source)], analyze)
    captured = capsys.readouterr()
    seen["exit"] = code
    return captured.out, captured.err, seen


def test_the_registry_has_one_report_for_each_name() -> None:
    reports = build_reports()

    assert [report.name for report in reports] == ["connections", "limits"]
    assert report_named(reports, "limits") is reports[1]
    assert report_named(reports, None) is None


def test_only_the_limits_report_adds_a_need_and_a_note() -> None:
    connections, limits = build_reports()

    assert (connections.needs, connections.note) == (frozenset(), None)
    assert limits.needs == frozenset({AnalysisNeed.ANALYSIS_LIMITS})
    assert limits.note is not None


def test_a_report_hands_its_needs_to_the_analysis(tmp_path: Path, capsys) -> None:
    _, _, limits_run = _run(tmp_path, capsys, ["--report", "limits"], _fake())
    _, _, connections_run = _run(tmp_path, capsys, ["--report", "connections"], _fake())
    _, _, plain_run = _run(tmp_path, capsys, [], _fake())

    assert limits_run["needs"] == frozenset({AnalysisNeed.ANALYSIS_LIMITS})
    assert "needs" not in connections_run and "needs" not in plain_run
    assert limits_run["report_kind"] == "limits" and plain_run["report_kind"] is None


def test_a_normal_run_writes_the_summary_then_the_note_of_each_report_with_something_to_show(tmp_path: Path, capsys) -> None:
    _, err, _ = _run(tmp_path, capsys, [], _fake(limits=LIMITS))

    lines = err.splitlines()
    assert lines[0].startswith("Verilinter") and lines[1].startswith("note: checks skipped for 1 unelaborated module")


def test_a_report_run_writes_neither_the_summary_nor_the_notes(tmp_path: Path, capsys) -> None:
    out, err, _ = _run(tmp_path, capsys, ["--report", "limits"], _fake(limits=LIMITS))

    assert err == "" and out.startswith("Analysis limits")


def test_the_truncation_warning_is_written_for_a_report_run_and_before_a_baseline_is_written(tmp_path: Path, capsys) -> None:
    analysis = _fake(truncations=(TRUNCATION,))

    _, report_err, _ = _run(tmp_path, capsys, ["--report", "connections"], analysis)
    baseline = tmp_path / "baseline.json"
    _, baseline_err, seen = _run(tmp_path, capsys, ["--write-baseline", str(baseline)], analysis)

    assert report_err.startswith("warning: analysis depth limit reached for 1 AST traversal(s)")
    assert baseline_err.startswith("warning: analysis depth limit reached") and baseline.exists() and seen["exit"] == 0


def test_verbose_names_each_truncation_with_its_place() -> None:
    assert truncation_notes(_fake(truncations=(TRUNCATION,)), verbose=True) == [
        "warning: [TRUNCATION] depth reached during query 'walk' at a.sv:3:4 (depth=9, limit=8)\n"
    ]
    assert truncation_notes(_fake(), verbose=True) == []


@pytest.mark.parametrize("which", ["always", "normal_run"])
def test_writing_a_kind_of_note_empties_it(which: str) -> None:
    notes = Notes(always=["a\n"], normal_run=["b\n"])
    stream = io.StringIO()

    getattr(notes, f"write_{which}")(stream)

    assert stream.getvalue() == ("a\n" if which == "always" else "b\n")
    assert getattr(notes, which) == []
