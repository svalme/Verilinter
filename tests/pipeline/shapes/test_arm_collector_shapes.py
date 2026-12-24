"""Keeping what the default values say of each generate arm climbs the tree no more than the walk already does.

The collector asks for the elaboration of the block of each arm as the walk reaches the construct. The chain of that block is the
chain the writes inside it use, so each is built once (`analysis/generate/chain.py`). Walking a nest of generate blocks with a write
at the bottom takes as many steps up the tree with the collector as without it, and the steps grow in a line with the depth."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.parser.parse import parse_file
from src.pkg.pipeline import workers
from src.pkg.pipeline.workers import lint_single_tree
from tests.support.designs import nested_generate_writes
from tests.support.pass_counting import count_calls
from tests.support.width_site_helpers import write

STEP_UP = "chain.py:step"


def _steps(tmp_path: Path, depth: int, collect: bool, monkeypatch: pytest.MonkeyPatch) -> int:
    path = write(tmp_path, f"nest{depth}.sv", nested_generate_writes(depth))
    tree = parse_file(str(path))
    if not collect:
        monkeypatch.setattr(workers.GenerateArmCollector, "observe", lambda self, vnode, ctx: None)
    return count_calls(lambda: lint_single_tree(str(path), tree), [STEP_UP])[STEP_UP]


def test_the_collector_adds_no_step_up_the_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for depth in (8, 16, 32):
        with monkeypatch.context() as patch:
            without = _steps(tmp_path, depth, False, patch)
        assert without > 0
        assert _steps(tmp_path, depth, True, monkeypatch) == without


def test_the_steps_grow_in_a_line_with_the_depth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    eight, sixteen, thirty_two = (_steps(tmp_path, depth, True, monkeypatch) for depth in (8, 16, 32))
    assert sixteen <= 2 * eight + 1
    assert thirty_two <= 2 * sixteen + 1
