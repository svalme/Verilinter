"""A generate loop that runs past the iteration cap gives no values, and the writers inside it are not judged on guessed ones.

`loop_iteration_values` answers None for a loop of 256 iterations or more. The callers read None as "the genvar is unbound":
an expression that uses it is unknown, never a number. The tests follow that answer through the driver rule that reads
the values: below the cap the values decide, and at it a write whose selector uses the genvar is not judged, with no
warning (a decision of the maintainer, to be revisited with the caps themselves)."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze
from src.pkg.vocabulary.findings.rule_selection import RuleSelection


def _multiple_driver_lines(path: Path, iterations: int, second_offset: int, first_index: str = "i") -> list[int]:
    """Two generate loops write bits of one vector; the second starts `second_offset` bits above the first. `first_index` is
    the index the first loop writes, in terms of its genvar `i`."""
    text = (
        "module m (input logic a, b, output logic [1023:0] v);\n"
        f"  for (genvar i = 0; i < {iterations}; i++) begin : g1\n"
        f"    assign v[{first_index}] = a;\n"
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


def test_writers_in_a_loop_at_the_cap_are_judged_when_the_index_is_a_straight_line_in_the_genvar(tmp_path: Path) -> None:
    """The header gives the bits each iteration writes (`generate/affine.py`), so the cap hides nothing."""
    assert _multiple_driver_lines(tmp_path / "c.sv", 256, 0) != []
    assert _multiple_driver_lines(tmp_path / "d.sv", 256, 256) == []


def test_writers_in_a_loop_at_the_cap_are_not_judged_when_the_index_is_not_a_straight_line(tmp_path: Path) -> None:
    """The cap hides which bits each iteration writes, so no conflict is claimed (and no warning is given, for now)."""
    assert _multiple_driver_lines(tmp_path / "g.sv", 256, 0, first_index="(i * i) % 256") == []


def test_a_write_in_a_capped_loop_that_does_not_use_the_genvar_is_still_judged(tmp_path: Path) -> None:
    """The cause is the unknown genvar, not the loop: a fixed bit written again outside the loop is a conflict."""
    text = (
        "module m (input logic a, b, output logic [511:0] v);\n"
        "  for (genvar i = 0; i < 300; i++) begin : g\n"
        "    assign v[0] = a;\n"
        "  end\n"
        "  assign v[0] = b;\n"
        "endmodule\n"
    )
    path = tmp_path / "e.sv"
    path.write_bytes(text.encode("utf-8"))
    result = analyze([path], jobs=1, use_cache=False, rule_selection=RuleSelection(enabled_codes=frozenset({"NO_MULTIPLE_DRIVERS"})))

    assert [d["line"] for d in result.diagnostics if d["code"] == "NO_MULTIPLE_DRIVERS"] != []


def test_the_cap_gives_no_warning_for_a_loop_that_runs_past_it(tmp_path: Path) -> None:
    path = tmp_path / "f.sv"
    _multiple_driver_lines(path, 256, 0)
    result = analyze([path], jobs=1, use_cache=False)

    assert not [d for d in result.diagnostics if "LIMIT" in d["code"]]
