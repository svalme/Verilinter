"""The breadth case kinds: a `gap` is a missed finding and an `overreport` a finding that should not be there."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.breadth_catalog import parse_breadth_cases

pytestmark = pytest.mark.meta

SNIPPET = "module top(output wire o);\n  assign o = 1'b0;\nendmodule\n"


def _parse(tmp_path: Path, marker: str, option: str = "") -> object:
    path = tmp_path / "SOME_RULE.sv"
    path.write_text(f"// breadth: {marker} | a title\n{option}{SNIPPET}", encoding="utf-8")
    return parse_breadth_cases(path)[0]


def test_an_overreport_expects_no_finding_by_default(tmp_path: Path) -> None:
    assert _parse(tmp_path, "overreport").expect == 0


def test_a_gap_expects_a_finding_by_default(tmp_path: Path) -> None:
    assert _parse(tmp_path, "gap").expect == 1


def test_a_gap_that_expects_no_finding_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="overreport"):
        _parse(tmp_path, "gap", "// expect: 0\n")


def test_an_overreport_may_state_a_smaller_count(tmp_path: Path) -> None:
    assert _parse(tmp_path, "overreport", "// expect: 1\n").expect == 1
