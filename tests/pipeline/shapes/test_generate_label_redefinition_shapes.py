"""How the work of finding a redefined generate label grows with the generate constructs of one scope.

Each construct is compared with the labels of the constructs before it, so the labels of a scope are read once for each
construct and not once for each pair of constructs."""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from tests.support.pass_counting import count_calls

LABELS_READ = "blocks.py:generate_construct_labels"


def _design(constructs: int) -> str:
    body = "".join(f"  if (A) begin : blk{i}\n    logic w{i};\n  end\n" for i in range(constructs))
    return f"module top #(parameter A = 1) ();\n{body}endmodule\n"


def _labels_read(root: Path, constructs: int) -> int:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(_design(constructs).encode("utf-8"))
    return count_calls(lambda: analyze([path], jobs=1, use_cache=False), [LABELS_READ])[LABELS_READ]


def test_the_labels_of_a_scope_are_read_a_fixed_number_of_times_for_each_construct(tmp_path: Path) -> None:
    eight, sixteen, thirty_two = (_labels_read(tmp_path / f"n{n}", n) for n in (8, 16, 32))

    assert eight > 0
    assert (sixteen - eight) * 2 == thirty_two - sixteen, (eight, sixteen, thirty_two)
