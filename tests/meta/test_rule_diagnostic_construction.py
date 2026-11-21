"""A rule builds a finding from a location through `BaseDiagnostic.report_at`, never by hand.

`report_at` copies the file and the macro `expansion` of a location. A rule file that wrote the line and column
itself would drop the `expansion` of a finding in a macro body, and each such copy would need the same fix."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

RULES_ROOT = Path(__file__).resolve().parents[2] / "src" / "pkg" / "rules"
BUILDER = "base_diagnostic.py"


def _writes_location_keys(tree: ast.AST) -> list[int]:
    lines = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            keys = {key.value for key in node.keys if isinstance(key, ast.Constant) and isinstance(key.value, str)}
            if {"line", "col"} & keys and "code" in keys:
                lines.append(node.lineno)
    return lines


def test_rule_files_build_findings_through_report_at() -> None:
    offenders = []
    for path in sorted(RULES_ROOT.rglob("*.py")):
        if path.name == BUILDER:
            continue
        for line in _writes_location_keys(ast.parse(path.read_text(encoding="utf-8"))):
            offenders.append(f"{path.relative_to(RULES_ROOT).as_posix()}:{line}")
    assert not offenders, "Build the finding with `self.report_at(location, message)`:\n" + "\n".join(offenders)


def test_report_at_keeps_file_and_expansion() -> None:
    from src.pkg.rules.base_diagnostic import BaseDiagnostic

    class Probe(BaseDiagnostic):
        code = "PROBE"

    expansion = {"macro": "M", "file": "m.svh", "line": 3, "col": 5}
    found = Probe().report_at({"line": 7, "col": 2, "file": "a.sv", "expansion": expansion}, "text")
    assert found == {"code": "PROBE", "line": 7, "col": 2, "message": "text", "file": "a.sv", "expansion": expansion}
    assert Probe().report_at({}) == {"code": "PROBE", "line": 0, "col": 0, "message": "No message"}
