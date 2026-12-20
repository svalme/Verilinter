"""How the work of the nearest-block question grows with the depth of the assignments below a block.

The blocking-assignment check of a clocked block asks, for each blocking assignment, whether the block it sits in is
combinational. The question used to climb from the assignment through every level of the nest to the block, so an
assignment at each level paid the depth. It now reads the nearest block, which each level keeps for the levels below.
The count below is of the block tests and of the nearest-block predicate checks made in one cold analysis; it must grow
by a fixed step per level, so the step from 16 levels to 32 is twice the step from 8 to 16."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze
from tests.support.designs import nested_assignments_in_block
from tests.support.pass_counting import count_calls_made_by

_QUERY = "sensitivity_and_reset.py:enclosing_combinational_style_always_block"


def _work(root: Path, depth: int, block_keyword: str) -> int:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(nested_assignments_in_block(depth, block_keyword).encode("utf-8"))

    def run() -> object:
        return analyze([path], jobs=1, use_cache=False)

    tests_of_the_block = count_calls_made_by(
        run, "sensitivity_and_reset.py:is_combinational_style_always_block", [_QUERY]
    )
    predicate_checks = count_calls_made_by(run, "node_kind_checks.py:is_procedural_block", ["enclosing_constructs.py:<lambda>"])
    return tests_of_the_block + predicate_checks


@pytest.mark.parametrize("block_keyword", ["always_comb", "always_ff"])
def test_the_nearest_block_question_grows_by_a_fixed_step_per_level(tmp_path: Path, block_keyword: str) -> None:
    eight, sixteen, thirty_two = (_work(tmp_path / f"d{depth}", depth, block_keyword) for depth in (8, 16, 32))

    assert thirty_two - sixteen == 2 * (sixteen - eight), (eight, sixteen, thirty_two)
