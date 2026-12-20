"""The package pre-scan keeps what each file exports in the store and reads it back while nothing it depends on changed."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis_store import AnalysisStore
from src.pkg.pipeline.engine import analyze
from src.pkg.pipeline.prescans import scan_packages
from tests.support.pass_counting import count_calls

PARSES = ["slang:fromFile"]


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def _scan(paths: list[Path], store: AnalysisStore, **kwargs) -> tuple[dict, int]:
    """The registry of one scan and how many files slang parsed to make it."""
    registry: dict = {}

    def run() -> None:
        registry.update(scan_packages(paths, store=store, **kwargs))

    return registry, count_calls(run, PARSES)["slang:fromFile"]


def _exports(registry: dict, package: str) -> set[str]:
    return {symbol["name"] for entry in registry[package] for symbol in entry["symbols"]}


def test_an_unchanged_package_file_is_not_parsed_again_and_gives_the_same_registry(tmp_path: Path) -> None:
    pkg = _write(tmp_path / "p.sv", "package p; localparam int W = 4; endpackage\n")
    store = AnalysisStore(tmp_path / "store.sqlite")

    first, first_parses = _scan([pkg], store)
    second, second_parses = _scan([pkg], store)

    assert first_parses > 0
    assert second_parses == 0
    assert second == first
    assert _exports(second, "p") == {"W"}


def test_an_edit_of_the_package_file_is_read_again(tmp_path: Path) -> None:
    pkg = _write(tmp_path / "p.sv", "package p; localparam int W = 4; endpackage\n")
    store = AnalysisStore(tmp_path / "store.sqlite")
    _scan([pkg], store)
    _write(pkg, "package p; localparam int W = 4; localparam int V = 2; endpackage\n")

    registry, parses = _scan([pkg], store)

    assert parses > 0
    assert _exports(registry, "p") == {"W", "V"}


def test_an_edit_of_an_included_header_is_read_again(tmp_path: Path) -> None:
    header = _write(tmp_path / "inc" / "w.svh", "`define WIDTH 4\n")
    pkg = _write(tmp_path / "p.sv", '`include "w.svh"\npackage p; localparam int W = `WIDTH; endpackage\n')
    store = AnalysisStore(tmp_path / "store.sqlite")
    include_dirs = [str(header.parent)]
    first, _ = _scan([pkg], store, include_dirs=include_dirs)
    _write(header, "`define WIDTH 8\n")

    second, parses = _scan([pkg], store, include_dirs=include_dirs)

    assert parses > 0
    assert second != first


def test_a_different_define_or_include_directory_is_a_different_entry(tmp_path: Path) -> None:
    pkg = _write(
        tmp_path / "p.sv",
        "package p;\n`ifdef WIDE\n  localparam int W = 8;\n`else\n  localparam int W = 4;\n`endif\nendpackage\n",
    )
    (tmp_path / "elsewhere").mkdir()
    store = AnalysisStore(tmp_path / "store.sqlite")
    narrow, _ = _scan([pkg], store, defines=[])
    wide, wide_parses = _scan([pkg], store, defines=["WIDE=1"])
    other_dir, other_dir_parses = _scan([pkg], store, defines=[], include_dirs=[str(tmp_path / "elsewhere")])
    narrow_again, narrow_parses = _scan([pkg], store, defines=[])

    assert wide_parses > 0 and other_dir_parses > 0
    assert narrow_parses == 0
    assert narrow_again == narrow
    assert wide != narrow
    assert other_dir == narrow


def test_files_that_export_nothing_are_kept_as_empty_results(tmp_path: Path) -> None:
    comment_only = _write(tmp_path / "notes.sv", "// a package of notes\nmodule m; endmodule\n")
    broken = _write(tmp_path / "broken.sv", "package q; localparam int W = ; endpackage\n")
    store = AnalysisStore(tmp_path / "store.sqlite")

    first, first_parses = _scan([comment_only, broken], store)
    second, second_parses = _scan([comment_only, broken], store)

    assert first == second == {}
    assert first_parses > 0
    assert second_parses == 0


def test_a_run_without_the_cache_parses_again_and_refreshes_the_entry(tmp_path: Path) -> None:
    pkg = _write(tmp_path / "p.sv", "package p; localparam int W = 4; endpackage\n")
    store = AnalysisStore(tmp_path / "store.sqlite")
    _scan([pkg], store)

    _registry, parses = _scan([pkg], store, use_cache=False)

    assert parses > 0


def test_the_rows_of_the_pre_scan_are_not_counted_as_analysed_files(tmp_path: Path) -> None:
    pkg = _write(tmp_path / "p.sv", "package p; localparam int W = 4; endpackage\n")
    store = AnalysisStore(tmp_path / "store.sqlite")

    _scan([pkg], store)

    assert store.status()["cached_files"] == 0


def test_a_whole_analysis_gives_the_same_findings_with_and_without_the_stored_scan(tmp_path: Path) -> None:
    pkg = _write(tmp_path / "p.sv", "package p; localparam int W = 4; endpackage\n")
    top = _write(
        tmp_path / "top.sv",
        "import p::*;\nmodule top(input logic [W-1:0] a, output logic y);\n  assign y = a[0];\nendmodule\n",
    )
    store_path = tmp_path / "store.sqlite"

    cold = analyze([pkg, top], jobs=1, store_path=store_path)
    warm_counts = count_calls(lambda: analyze([pkg, top], jobs=1, store_path=store_path), PARSES)
    warm = analyze([pkg, top], jobs=1, store_path=store_path)
    uncached = analyze([pkg, top], jobs=1, use_cache=False)

    assert warm.diagnostics == cold.diagnostics == uncached.diagnostics
    assert warm_counts["slang:fromFile"] < count_calls(lambda: analyze([pkg, top], jobs=1, use_cache=False), PARSES)["slang:fromFile"]
