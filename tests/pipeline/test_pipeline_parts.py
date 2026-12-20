"""The functions the pipeline reads and walks a file with are one value passed in, not names looked up in another module."""
from __future__ import annotations

from pathlib import Path

import pytest

import src.run_lint as run_lint_module
from src.pkg.pipeline.engine import analyze
from src.pkg.parser import parse as parse_module
from src.pkg.pipeline.parts import DEFAULT_PARTS, PipelineParts
from src.pkg.walk.walker import Walker

SOURCE = "module a(input logic x, output logic y);\n  assign y = x;\nendmodule\n"


def _source(root: Path) -> Path:
    path = root / "a.sv"
    path.write_text(SOURCE, encoding="utf-8")
    return path


def test_the_default_parts_are_the_real_functions() -> None:
    assert DEFAULT_PARTS.parse_file is parse_module.parse_file
    assert DEFAULT_PARTS.file_uses_default_nettype_none is parse_module.file_uses_default_nettype_none
    assert DEFAULT_PARTS.walker is Walker


def test_a_parse_function_in_the_parts_is_the_one_the_run_parses_with(tmp_path: Path) -> None:
    calls: list[str] = []

    def counting_parse(path: str, include_dirs=None):
        calls.append(path)
        return parse_module.parse_file(path)

    analyze([_source(tmp_path)], jobs=1, use_cache=False, parts=PipelineParts(parse_file=counting_parse))

    assert len(calls) == 2  # once to record the module ports, once for the file's own walk


def test_other_parts_keep_the_run_in_this_process_whatever_the_job_count(tmp_path: Path) -> None:
    calls: list[str] = []

    def counting_parse(path: str, include_dirs=None):
        calls.append(path)
        return parse_module.parse_file(path)

    analyze([_source(tmp_path)], jobs=2, use_cache=False, parts=PipelineParts(parse_file=counting_parse))

    assert len(calls) == 2


def test_replacing_a_name_of_the_entry_module_does_not_change_what_the_pipeline_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_args, **_kwargs):
        raise AssertionError("the pipeline must not read this name from the entry module")

    source = _source(tmp_path)
    expected = analyze([source], jobs=1, use_cache=False).diagnostics
    monkeypatch.setattr(run_lint_module, "parse_file", refuse)
    monkeypatch.setattr(run_lint_module, "Walker", refuse)

    assert expected
    assert analyze([source], jobs=1, use_cache=False).diagnostics == expected
