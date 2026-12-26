"""How often the combination recorder reads the packed dimensions of a type from the compiler.

An expression's entry keeps the packed ranges of its type. A design names a handful of types in thousands of expressions, so
the number of times the recorder reads dimensions from the compiler follows the types in the design and not the expressions."""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from tests.support.pass_counting import count_calls

RANGES = "recorder.py:_packed_ranges"


def _design(uses: int) -> str:
    drivers = "".join(f"  assign w{i} = a[{i % 4}] ^ a[0];\n  assign v{i} = a;\n" for i in range(uses))
    wires = "".join(f"  wire [3:0] v{i};\n  wire w{i};\n" for i in range(uses))
    return (
        "module top #(parameter W = 4) ();\n"
        "  logic [W-1:0] a;\n  logic [1:0][3:0] b;\n"
        + wires
        + drivers
        + "  assign a = b[0];\nendmodule\n"
    )


def _reads(root: Path, uses: int) -> int:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(_design(uses).encode("utf-8"))
    return count_calls(lambda: analyze([path], jobs=1, use_cache=False), [RANGES])[RANGES]


def test_dimensions_are_read_once_for_each_type_not_for_each_expression(tmp_path: Path) -> None:
    few, some, many = (_reads(tmp_path / f"n{n}", n) for n in (2, 10, 40))

    assert few >= 1, "the recorder read no dimensions"
    assert few == some == many, (few, some, many)
