"""The range a declarator gives: `Symbol.msb` and `Symbol.lsb` are the bounds of its first packed dimension.

A packed dimension `[a:b]` gives `(a, b)` as written (`[0:7]` gives `(0, 7)`). A declarator with no packed
dimension, a dimension that is unknown, or a type name before the dimension has no range. Unpacked dimensions do not
change it.
"""
from __future__ import annotations

import pytest

from src.pkg.pipeline.engine import LintPipeline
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

# name: (msb, lsb)
EXPECTED = {
    "a": (7, 0),
    "b": (3, 0),
    "c": (3, 0),
    "d": (None, None),
    "e": (0, 7),
    "f": (7, 0),
    "g": (3, 0),
    "h": (None, None),
    "i": (None, None),
    "j": (7, 0),
    "k": (None, None),
    "p": (None, None),
    "q": (None, None),
    "r": (None, None),
    "s": (None, None),
    "t": (7, 0),
    "u": (7, 0),
    "v": (4, 0),
}


@pytest.fixture(scope="module")
def symbols() -> dict:
    result = LintPipeline().analyze_trees([("dimensions.sv", parse_text(SOURCE))])
    return result.symbol_table.modules["m"][0].symbols


@pytest.mark.parametrize("name", EXPECTED)
def test_a_declarator_has_the_range_of_its_first_packed_dimension(symbols: dict, name: str) -> None:
    symbol = symbols[name]

    assert (symbol.msb, symbol.lsb) == EXPECTED[name]
