"""How finding a conditional link's position in an if / else-if chain grows with chain length."""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from tests.support.designs import else_if_chain
from tests.support.pass_counting import count_calls


def _counts(root: Path, branches: int) -> dict[str, int]:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(else_if_chain(branches).encode("utf-8"))
    return count_calls(
        lambda: analyze([path], jobs=1, use_cache=False),
        ["conditional_shapes.py:is_else_if_continuation", "conditional_shapes.py:else_if_chain_position"],
    )


def test_else_if_chain_position_does_not_walk_back_to_chain_head_per_link(tmp_path: Path) -> None:
    # each link's chain position must be found in constant work per link (linear across the chain, not quadratic)
    eight, sixteen, thirty_two = (_counts(tmp_path / f"n{n}", n) for n in (8, 16, 32))

    for name in ("conditional_shapes.py:is_else_if_continuation", "conditional_shapes.py:else_if_chain_position"):
        c8, c16, c32 = (eight[name], sixteen[name], thirty_two[name])
        assert c16 > c8, (name, c8, c16)
        assert c32 - c16 == 2 * (c16 - c8), (name, c8, c16, c32)
