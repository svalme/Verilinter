"""A finding inside a macro body is reported at the macro use; the output names the macro and the body line,
and the message text is the rule's own."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.pkg.output import format_text
from src.run_lint import main

SOURCE = r"""`timescale 1ns/1ps
`define INIT_CHECK(name, expr) \
  initial begin : name assert (expr); end

module m (input logic a_x, output logic y_o);
  `INIT_CHECK(w_ok, 1 > 0)
  assign y_o = a_x;
endmodule
"""


def _output(path: Path, capsys: pytest.CaptureFixture[str], fmt: str) -> str:
    main(["--format", fmt, str(path)])
    return capsys.readouterr().out


@pytest.fixture
def source_file(tmp_path: Path) -> Path:
    path = tmp_path / "m.sv"
    path.write_text(SOURCE, encoding="utf-8", newline="\n")
    return path


def test_json_carries_the_macro_and_the_body_place_and_keeps_the_rule_message(
    source_file: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    findings = json.loads(_output(source_file, capsys, "json"))
    initial = next(item for item in findings if item["code"] == "NO_INITIAL_BLOCK")
    assert (initial["line"], initial["col"]) == (6, 3)
    assert initial["expansion"]["macro"] == "INIT_CHECK"
    assert initial["expansion"]["line"] in (2, 3)
    assert initial["message"] == "Use of initial blocks can be unsafe in synthesizable RTL"


def test_a_finding_on_written_code_has_no_expansion(source_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
    findings = json.loads(_output(source_file, capsys, "json"))
    written = [item for item in findings if item["code"] == "PORT_DIRECTION_SUFFIX"]
    assert written and all("expansion" not in item for item in written)


def test_text_output_names_the_macro_and_the_body_place(source_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
    text = _output(source_file, capsys, "text")
    line = next(row for row in text.splitlines() if "NO_INITIAL_BLOCK" in row)
    assert "in the expansion of macro `INIT_CHECK`" in line
    assert line.rstrip(")").rsplit(":", 2)[-2] in ("2", "3")


def test_sarif_lists_the_macro_body_as_a_related_location(source_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run = json.loads(_output(source_file, capsys, "sarif"))["runs"][0]
    result = next(item for item in run["results"] if item["ruleId"] == "NO_INITIAL_BLOCK")
    related = result["relatedLocations"][0]
    assert "INIT_CHECK" in related["message"]["text"]
    assert related["physicalLocation"]["region"]["startLine"] in (2, 3)


def test_format_text_without_an_expansion_is_unchanged() -> None:
    line = format_text([{"code": "A", "severity": "warning", "file": "a.v", "line": 1, "col": 2, "message": "m"}])
    assert line == "a.v:1:2 - [A] [WARNING] m\n"
