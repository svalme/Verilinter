"""How the work of registering a driver block grows with the number of identifier uses inside it.

Each identifier use inside an `always` block or a continuous assign asks which block owns the write. What a use event records
for that block (its id, its location and its kind) depends on the block alone, so it is worked out once for the block and the
other uses read it. The work of a design follows its number of blocks, not its number of identifier uses."""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from tests.support.pass_counting import count_calls

KIND_OF_BLOCK = "block_kind.py:driver_block_category"


def _block_with_uses(uses: int) -> str:
    body = "".join(f"    y = y + a + {index};\n" for index in range(uses))
    return (
        "module top(input logic [7:0] a, output logic [7:0] y);\n"
        "  always_comb begin\n"
        "    y = a;\n"
        f"{body}"
        "  end\n"
        "endmodule\n"
    )


def _blocks_with_uses(uses: int) -> str:
    """Two blocks and one continuous assign, so a count that follows the blocks stays the same as the uses grow."""
    return _block_with_uses(uses) + (
        "module other(input logic [7:0] a, output logic [7:0] y, output logic [7:0] z);\n"
        f"  assign z = a + {'a + ' * uses}a;\n"
        "  always_comb y = a;\n"
        "endmodule\n"
    )


def _kind_calls(root: Path, source: str) -> int:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(source.encode("utf-8"))
    return count_calls(lambda: analyze([path], jobs=1, use_cache=False), [KIND_OF_BLOCK])[KIND_OF_BLOCK]


def test_the_kind_of_a_block_is_read_once_however_many_uses_it_holds(tmp_path: Path) -> None:
    eight, sixteen, thirty_two = (_kind_calls(tmp_path / f"n{n}", _block_with_uses(n)) for n in (8, 16, 32))

    assert eight >= 1, "no driver block was registered"
    assert eight == sixteen == thirty_two, (eight, sixteen, thirty_two)


def test_the_kind_of_a_block_is_read_once_for_blocks_and_continuous_assigns(tmp_path: Path) -> None:
    eight, sixteen, thirty_two = (_kind_calls(tmp_path / f"n{n}", _blocks_with_uses(n)) for n in (8, 16, 32))

    assert eight >= 3, "the blocks and the continuous assign were not all registered"
    assert eight == sixteen == thirty_two, (eight, sixteen, thirty_two)
