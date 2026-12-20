"""How the work of the block-local temporary check grows with the depth of the reads below the block.

For each variable a combinational block assigns conditionally, the check looks at every occurrence of it in the module:
how it is accessed (the assignments and unary writes above it), whether it sits inside the block, and whether a statement
ahead of it in an enclosing list assigns the name. Each of the three used to climb from the occurrence to the block or the
root, so reads at every level of a nest paid the depth each time. The count below is of the visited-set checks the chain
walks and the fallback climb make in one cold analysis; it must grow by a fixed step per level, so the step from 16
levels to 32 is twice the step from 8 to 16."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze
from tests.support.designs import nested_temporary_reads
from tests.support.pass_counting import count_calls_made_by

TEMPORARY_CLIMBS = ["node_chain.py:chain_value", "temporaries.py:_is_inside"]


def _checks(root: Path, depth: int) -> int:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(nested_temporary_reads(depth).encode("utf-8"))
    return count_calls_made_by(
        lambda: analyze([path], jobs=1, use_cache=False), "visited_once.py:first_time", TEMPORARY_CLIMBS
    )


@pytest.fixture(scope="module")
def checks_by_depth(tmp_path_factory: pytest.TempPathFactory) -> dict[int, int]:
    root = tmp_path_factory.mktemp("temporary_ancestry")
    return {depth: _checks(root / f"d{depth}", depth) for depth in (8, 16, 32)}


def test_the_temporary_check_climbs_grow_by_a_fixed_step_per_level(checks_by_depth: dict[int, int]) -> None:
    eight, sixteen, thirty_two = (checks_by_depth[depth] for depth in (8, 16, 32))

    assert thirty_two - sixteen == 2 * (sixteen - eight), (eight, sixteen, thirty_two)
