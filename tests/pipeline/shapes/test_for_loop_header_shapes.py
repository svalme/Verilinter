"""How the work of the for-loop header question grows with the depth of the assignments below a block.

Two decisions ask whether an assignment sits in the init, stop or step clause of its nearest `for` loop: the latch scan
(a loop variable is not storage) and the blocking-assignment check of a clocked block. Each used to climb from every
assignment to the nearest loop or the root, so an assignment at each level of a nest paid the depth. The count below is of
the visited-set checks the chain walks make in one cold analysis; it must grow by a fixed step per level, so the step
from 16 levels to 32 is twice the step from 8 to 16."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze
from tests.support.designs import nested_assignments_in_block
from tests.support.pass_counting import count_calls_made_by


def _checks(root: Path, depth: int, block_keyword: str) -> int:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(nested_assignments_in_block(depth, block_keyword).encode("utf-8"))
    return count_calls_made_by(
        lambda: analyze([path], jobs=1, use_cache=False), "visited_once.py:first_time", ["node_chain.py:chain_value"]
    )


@pytest.mark.parametrize("block_keyword", ["always_comb", "always_ff"])
def test_the_for_loop_header_climbs_grow_by_a_fixed_step_per_level(tmp_path: Path, block_keyword: str) -> None:
    eight, sixteen, thirty_two = (_checks(tmp_path / f"d{depth}", depth, block_keyword) for depth in (8, 16, 32))

    assert thirty_two - sixteen == 2 * (sixteen - eight), (eight, sixteen, thirty_two)
