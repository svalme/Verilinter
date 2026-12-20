"""How the work of the call-context questions grows with the depth of a use below the root.

Three questions ask what call a use sits in: the formal direction of a user subroutine argument, whether it is the output
argument of a system task and whether it is inside a type-query system function. Each used to climb from the use to the
root, so a use under a deep nest paid its depth three times, in a design with no call at all. The count below is of the
visited-set checks those climbs make in one cold analysis; it must grow by a fixed step per level, so the step from 16
levels to 32 is twice the step from 8 to 16."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze
from tests.support.designs import nested_generate_writes
from tests.support.pass_counting import count_calls_made_by

CALL_CONTEXT_CLIMBS = [
    "subroutines.py:subroutine_formal_direction",
    "system_tasks.py:is_system_task_output_argument",
    "structural_name_predicates.py:is_type_query_argument",
    "node_chain.py:chain_value",
]


def _checks(root: Path, depth: int) -> int:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(nested_generate_writes(depth).encode("utf-8"))
    return count_calls_made_by(
        lambda: analyze([path], jobs=1, use_cache=False), "visited_once.py:first_time", CALL_CONTEXT_CLIMBS
    )


@pytest.fixture(scope="module")
def checks_by_depth(tmp_path_factory: pytest.TempPathFactory) -> dict[int, int]:
    root = tmp_path_factory.mktemp("call_context")
    return {depth: _checks(root / f"d{depth}", depth) for depth in (8, 16, 32)}


def test_the_call_context_climbs_grow_by_a_fixed_step_per_level(checks_by_depth) -> None:
    eight, sixteen, thirty_two = (checks_by_depth[depth] for depth in (8, 16, 32))

    assert thirty_two - sixteen == 2 * (sixteen - eight), (eight, sixteen, thirty_two)
