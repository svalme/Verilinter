"""The elaboration limit is reported by the in-memory analysis as it is by the analysis of files.

`analyze_trees` and `analyze_paths` build the combinations the same way, and both write the `ELABORATION_LIMIT` warning of a
capped module from them. The cap is lowered for the test, so the check runs in a moment.
"""
from __future__ import annotations

import pytest

from src.pkg.elaboration import width_walker
from src.pkg.engine import LintPipeline
from tests.support.lint_harness import parse_text

TREE = """
module top (output logic y);
  t #(.N(1)) u (.y(y));
endmodule
module t #(parameter int unsigned N = 1) (output logic y);
  if (N != 0) begin : g
    t #(.N(N * 2)) l (.y(y));
    t #(.N(N * 2 + 1)) r (.y(y));
  end
  assign y = 1'b0;
endmodule
"""


@pytest.fixture
def capped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", 20)


def test_a_capped_module_is_reported_once_with_its_place(capped: None) -> None:
    result = LintPipeline().analyze_trees([("tree.sv", parse_text(TREE.strip() + "\n"))], allow_parse_errors=True, assignment_sources={"tree.sv": TREE.strip() + "\n"})

    limits = [d for d in result.diagnostics if d.get("code") == "ELABORATION_LIMIT"]
    assert len(limits) == 1
    assert "'t'" in limits[0]["message"]
    assert limits[0]["file"] == "tree.sv"
    assert limits[0]["line"] == 4  # where module t is declared


def test_a_module_below_the_cap_is_not_reported(capped: None) -> None:
    source = TREE.replace("if (N != 0)", "if (N < 4)").strip() + "\n"  # the same tree, stopped at 7 values of N

    result = LintPipeline().analyze_trees([("tree.sv", parse_text(source))], allow_parse_errors=True, assignment_sources={"tree.sv": source})

    assert not [d for d in result.diagnostics if d.get("code") == "ELABORATION_LIMIT"]
