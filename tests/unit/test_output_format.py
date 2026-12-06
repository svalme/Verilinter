"""The output format is an enum that reads and writes as the names `--format` and the configuration have always accepted."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from src.pkg.config import LintConfig, OutputFormat, config_from_cli, load_config
from src.pkg.output import render_diagnostics
from src.run_lint import _build_lint_parser, analyze

CLI_DEFAULTS = dict(profile=None, rules=None, categories=None, defines=None, jobs=None, severity=None, baseline=None, store=None, no_cache=False)
DATA = Path(__file__).resolve().parents[1] / "data" / "self_assignment.v"


def test_the_members_are_the_names_the_command_line_accepts() -> None:
    assert [str(f) for f in OutputFormat] == ["text", "json", "sarif"]
    assert next(a for a in _build_lint_parser()._actions if a.dest == "fmt").choices == [str(f) for f in OutputFormat]


def test_the_default_format_is_text_and_a_command_line_choice_is_a_member() -> None:
    assert LintConfig().fmt is OutputFormat.TEXT
    assert config_from_cli(fmt=None, **CLI_DEFAULTS).fmt is OutputFormat.TEXT
    assert config_from_cli(fmt="sarif", **CLI_DEFAULTS).fmt is OutputFormat.SARIF


def test_the_configuration_file_parses_the_format(tmp_path) -> None:
    path = tmp_path / "verilinter.toml"
    path.write_text('format = "json"\n', encoding="utf-8")

    assert load_config(path).fmt is OutputFormat.JSON


@pytest.mark.parametrize("value", ['"yaml"', '"JSON"', "5", '["json"]'])
def test_an_unknown_format_in_the_configuration_file_is_an_error_that_lists_the_valid_ones(tmp_path, value) -> None:
    path = tmp_path / "verilinter.toml"
    path.write_text(f"format = {value}\n", encoding="utf-8")

    with pytest.raises(ValueError, match="config field 'format' must be one of: text, json, sarif"):
        load_config(path)


def test_every_member_renders_and_a_text_name_renders_the_same() -> None:
    for member in OutputFormat:
        assert render_diagnostics([], member) == render_diagnostics([], str(member))


def test_an_unknown_format_is_an_error_when_rendering() -> None:
    with pytest.raises(ValueError, match="unknown output format 'xml'"):
        render_diagnostics([], "xml")


def test_the_store_records_the_format_as_its_name(tmp_path) -> None:
    store_path = tmp_path / "verilinter.sqlite"

    analyze([DATA], store_path=store_path, fmt=OutputFormat.SARIF)

    with sqlite3.connect(store_path) as connection:
        stored = connection.execute("SELECT format FROM analysis_runs").fetchall()
    assert stored == [("sarif",)]
    assert type(stored[0][0]) is str
