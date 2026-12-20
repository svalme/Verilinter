"""How the work of reporting a deeply nested block that ends an else-if chain grows with the length of the chain.

The rule places its finding on the first `if` of the chain, which the check that decided to report already worked out
through the walk's context. The report reads that answer, so the chain is stepped through once for the whole analysis:
`links - 1` steps. Asking again without the context took the same steps a second time."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze
from tests.support.designs import deeply_nested_late_branch_block
from tests.support.pass_counting import count_calls

STEP = "conditional_shapes.py:step"


def _steps_and_line(root: Path, links: int) -> tuple[int, int]:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(deeply_nested_late_branch_block(links).encode("utf-8"))
    found: list[dict] = []

    def run() -> None:
        found.extend(d for d in analyze([path], jobs=1, use_cache=False).diagnostics if d["code"] == "DEEPLY_NESTED_BLOCK")

    steps = count_calls(run, [STEP])[STEP]
    [finding] = found
    return steps, finding["line"]


@pytest.mark.parametrize("links", [8, 16, 32])
def test_the_chain_is_stepped_through_once_for_the_check_and_the_report(tmp_path: Path, links: int) -> None:
    steps, line = _steps_and_line(tmp_path, links)

    assert steps == links - 1
    assert line == 4  # the head of the chain, the first `if` below the opening of the outer block
