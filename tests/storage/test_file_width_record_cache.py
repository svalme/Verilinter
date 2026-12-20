"""The width findings follow a width that a package function gives, and a file's cached result is reused while its inputs are unchanged."""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze

PACKAGE = """package pk;
  function automatic int unsigned w();
    return {width};
  endfunction
endpackage
"""

TOP = """module top(input logic [7:0] a, output logic o);
  logic [pk::w()-1:0] v;
  assign v = '0;
  assign o = a == v;
endmodule
"""


class Project:
    def __init__(self, tmp_path: Path) -> None:
        self.root = tmp_path
        self.store_path = tmp_path / "store.sqlite"
        self.set_width(12)
        (tmp_path / "top.sv").write_bytes(TOP.encode("utf-8"))

    def set_width(self, width: int) -> None:
        (self.root / "pk.sv").write_bytes(PACKAGE.format(width=width).encode("utf-8"))

    def run(self, **overrides):
        paths = [self.root / "pk.sv", self.root / "top.sv"]
        return analyze(paths, rule_profile="rtl_strict", store_path=self.store_path, **overrides)


def _comparison_findings(result) -> list[str]:
    return [d["message"] for d in result.diagnostics if d["code"] == "COMPARISON_WIDTH_MISMATCH"]


def test_the_width_from_a_package_function_reaches_the_comparison_rule(tmp_path: Path) -> None:
    result = Project(tmp_path).run()

    assert len(_comparison_findings(result)) == 1


def test_a_second_run_reuses_every_file_and_reports_the_same_findings(tmp_path: Path) -> None:
    project = Project(tmp_path)
    first = project.run()
    second = project.run()

    assert second.cache_stats == {"hits": 2, "misses": 0}
    assert first.diagnostics == second.diagnostics


def test_an_edit_inside_a_package_function_runs_the_files_again(tmp_path: Path) -> None:
    project = Project(tmp_path)
    project.run()
    project.set_width(8)
    after = project.run()

    assert after.cache_stats["misses"] >= 1
    assert _comparison_findings(after) == []


def test_a_run_without_elaborated_widths_does_not_reuse_a_result_built_with_them(tmp_path: Path) -> None:
    project = Project(tmp_path)
    project.run()
    without = project.run(elaborated_widths=False)

    assert without.cache_stats["hits"] == 0
    assert _comparison_findings(without) == []
    assert project.run().cache_stats == {"hits": 2, "misses": 0}
