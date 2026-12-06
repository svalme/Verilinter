"""The widths a declarator's dimensions give: per dimension, as a whole, and as the first range.

A packed dimension `[a:b]` has `abs(a - b) + 1` bits. A packed list keeps `None` for a dimension that is unknown; the
whole width is unknown when one dimension is. An unpacked dimension is a range or a single size (`x [4]`), and a
range that is present but unknown stays unknown and is not read as a size. Dimensions written after a type name
(`w_t [1:0] x`) multiply the type's width. The range of a symbol is its first packed dimension.
"""
from __future__ import annotations

import pytest

from src.pkg.engine import LintPipeline
from src.pkg.parser.parse import parse_text

SOURCE = """
module m;
  localparam N = 4;
  typedef logic [3:0] w_t;
  logic [7:0] a;
  logic [N-1:0] b;
  logic [3:0][7:0] c;
  logic [MISSING:0] d;
  logic [0:7] e;
  logic [7:0] f [4];
  logic [3:0] g [0:15];
  logic h [MISSING];
  logic i [MISSING:0];
  logic [7:0] j [N];
  w_t k [2];
  w_t [1:0] p;
  w_t [MISSING:0] q;
  w_t r;
  logic [7:0][MISSING:0] t;
  logic s;
  logic [7:0] u [3:0][N];
  logic [N:0] v [MISSING][2];
endmodule
"""

# name: (bit width, packed widths, unpacked widths, (msb, lsb))
EXPECTED = {
    "a": (8, [8], [], (7, 0)),
    "b": (4, [4], [], (3, 0)),
    "c": (32, [4, 8], [], (3, 0)),
    "d": (None, [None], [], (None, None)),
    "e": (8, [8], [], (0, 7)),
    "f": (8, [8], [4], (7, 0)),
    "g": (4, [4], [16], (3, 0)),
    "h": (1, [], [None], (0, 0)),
    "i": (1, [], [None], (0, 0)),
    "j": (8, [8], [4], (7, 0)),
    "k": (4, [], [2], (None, None)),
    "p": (8, [], [], (None, None)),
    "q": (None, [], [], (None, None)),
    "r": (4, [], [], (None, None)),
    "s": (1, [], [], (0, 0)),
    "t": (None, [8, None], [], (7, 0)),
    "u": (8, [8], [4, 4], (7, 0)),
    "v": (5, [5], [None, 2], (4, 0)),
}


@pytest.fixture(scope="module")
def symbols() -> dict:
    result = LintPipeline().analyze_trees([("dimensions.sv", parse_text(SOURCE))])
    return result.symbol_table.modules["m"][0].symbols


@pytest.mark.parametrize("name", EXPECTED)
def test_a_declarator_has_the_widths_its_dimensions_give(symbols: dict, name: str) -> None:
    symbol = symbols[name]

    assert (
        symbol.bit_width,
        symbol.packed_dimension_widths,
        symbol.unpacked_dimension_widths,
        (symbol.msb, symbol.lsb),
    ) == EXPECTED[name]
