"""One file has one spelling in every finding of it, whether Stage 1 or Stage 2 made the finding.

A baseline or a stored verdict names a finding by its file, so the same file spelled two ways would not match itself. The parser
spells a path relative to the working directory; a Stage 2 finding takes that spelling from the result of the file's own worker.
Each test names its file differently: the normal form of a relative name is kept for the life of the process, so one name used
from two working directories would be read as the first one's file.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze

STAGE_1 = "MISSING_TIMESCALE_DIRECTIVE"
STAGE_2 = "ASSIGNMENT_TRUNCATION"
NARROWING = "module m #(parameter int W = 4) (input integer i, output logic [W-1:0] y);\n  assign y = i;\nendmodule\n"


def _spellings(path: Path, include_dirs: list[str] | None = None) -> dict[str, set[str]]:
    result = analyze([path], jobs=1, use_cache=False, include_dirs=include_dirs)
    spelled: dict[str, set[str]] = {}
    for diagnostic in result.diagnostics:
        spelled.setdefault(diagnostic["code"], set()).add(diagnostic["file"])
    return spelled


@pytest.fixture
def work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "work"
    (folder / "sub").mkdir(parents=True)
    monkeypatch.chdir(folder)
    return folder


def test_a_file_given_by_an_absolute_path_is_spelled_alike_by_both_stages(work: Path) -> None:
    path = work / "sub" / "absolute.sv"
    path.write_text(NARROWING, encoding="utf-8", newline="\n")

    spelled = _spellings(path.resolve())

    assert spelled[STAGE_2], "the design must give a Stage 2 finding"
    assert spelled[STAGE_1] == spelled[STAGE_2] == {str(Path("sub") / "absolute.sv")}


def test_a_file_given_by_a_path_that_climbs_out_of_a_folder_is_spelled_alike(work: Path) -> None:
    (work / "climbing.sv").write_text(NARROWING, encoding="utf-8", newline="\n")

    spelled = _spellings(Path("sub") / ".." / "climbing.sv")

    assert spelled[STAGE_2], "the design must give a Stage 2 finding"
    assert spelled[STAGE_1] == spelled[STAGE_2] == {"climbing.sv"}


def test_a_file_that_starts_with_an_include_is_spelled_by_its_own_name(work: Path) -> None:
    (work / "h.svh").write_text("localparam int UNUSED_H = 1;\n", encoding="utf-8", newline="\n")
    path = work / "including.sv"
    path.write_text('`include "h.svh"\n' + NARROWING, encoding="utf-8", newline="\n")

    spelled = _spellings(path.resolve(), include_dirs=[str(work)])

    assert spelled[STAGE_2], "the design must give a Stage 2 finding"
    assert spelled[STAGE_1] == spelled[STAGE_2] == {"including.sv"}
