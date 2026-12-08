"""A generate loop that runs past the iteration cap gives no values, and the writers inside it are not judged on guessed ones.

`loop_iteration_values` answers None for a loop of 256 iterations or more. The callers read None as "the genvar is unbound":
an expression that uses it is unknown, never a number. The tests follow that answer through the driver rule that reads
the values, below the cap (the values decide) and at it (they cannot)."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.engine import analyze
from src.pkg.vocabulary.findings.rule_selection import RuleSelection


def _multiple_driver_lines(path: Path, iterations: int, second_offset: int) -> list[int]:
    """Two generate loops write bits of one vector; the second starts `second_offset` bits above the first."""
    text = (
        "module m (input logic a, b, output logic [1023:0] v);\n"
        f"  for (genvar i = 0; i < {iterations}; i++) begin : g1\n"
        "    assign v[i] = a;\n"
        "  end\n"
        f"  for (genvar j = 0; j < {iterations}; j++) begin : g2\n"
        f"    assign v[j + {second_offset}] = b;\n"
        "  end\n"
        "endmodule\n"
    )
    path.write_bytes(text.encode("utf-8"))
    result = analyze([path], jobs=1, use_cache=False, rule_selection=RuleSelection(enabled_codes=frozenset({"NO_MULTIPLE_DRIVERS"})))
    return sorted(d["line"] for d in result.diagnostics if d["code"] == "NO_MULTIPLE_DRIVERS")


def test_below_the_cap_the_values_decide_disjoint_writers_are_clean_and_overlapping_ones_are_reported(tmp_path: Path) -> None:
    assert _multiple_driver_lines(tmp_path / "a.sv", 255, 255) == []
    assert _multiple_driver_lines(tmp_path / "b.sv", 255, 0) != []


def test_overlapping_writers_in_a_loop_at_the_cap_are_still_reported(tmp_path: Path) -> None:
    """The unresolved loop is never read as 'no writers': a real overlap is not dropped."""
    assert _multiple_driver_lines(tmp_path / "c.sv", 256, 0) != []


def test_disjoint_writers_in_a_loop_at_the_cap_are_reported_as_possibly_overlapping(tmp_path: Path) -> None:
    """Current behavior, recorded as an open question for the maintainer: with no values the rule cannot tell disjoint from
    overlapping writers, and it reports. The uncertainty is not turned into a clean result, but the report reads as a
    definite conflict."""
    assert _multiple_driver_lines(tmp_path / "d.sv", 256, 256) != []
