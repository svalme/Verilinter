"""The cached forms of the syntax ancestry questions of an identifier occurrence give the answers of the plain climb."""
from __future__ import annotations

import pytest

from src.pkg.parser.parse import parse_text
from src.pkg.parser._syntax_queries.access import _identifier_access_modes_over_ancestors
from src.pkg.parser.syntax import (
    is_procedural_block,
    iter_identifier_nodes,
    syntax_enclosing_procedural_block,
    syntax_identifier_access_modes,
)

SOURCE = """
module top(input logic clk, input logic [3:0] a, input logic [1:0] i, output logic [3:0] y);
  logic [3:0] m [0:3];
  logic [3:0] r, s, t;
  assign y = r + s;
  always_ff @(posedge clk) begin
    r <= a;
    m[i] <= a;
    s += a;
    s++;
    if (a[i]) begin
      t = ~a;
      r = t + (s = a);
    end
  end
  always_comb begin
    if (a[0]) begin
      if (a[1]) t = a;
      s = t;
    end
  end
  initial begin
    $display("%d", r);
    t = {r[i], s[1:0]};
  end
endmodule
"""


def _plain_ancestors(raw: object) -> list[object]:
    ancestors: list[object] = []
    current = getattr(raw, "parent", None)
    while current is not None:
        ancestors.append(current)
        current = getattr(current, "parent", None)
    return ancestors


def _plain_enclosing_block(raw: object) -> object | None:
    return next((ancestor for ancestor in _plain_ancestors(raw) if is_procedural_block(ancestor)), None)


@pytest.fixture(scope="module")
def occurrences() -> list[object]:
    found = [occurrence for _name, occurrence in iter_identifier_nodes(parse_text(SOURCE).root)]
    assert len(found) > 25
    return found


def test_the_access_modes_with_a_cache_match_the_plain_climb(occurrences: list[object]) -> None:
    cache: dict[object, object] = {}
    for occurrence in occurrences:
        expected = _identifier_access_modes_over_ancestors(_plain_ancestors(occurrence), occurrence)  # type: ignore[arg-type]
        assert syntax_identifier_access_modes(occurrence) == expected  # type: ignore[arg-type]
        assert syntax_identifier_access_modes(occurrence, cache) == expected  # type: ignore[arg-type]
        assert syntax_identifier_access_modes(occurrence, cache) == expected  # type: ignore[arg-type]


def test_the_access_modes_cover_reads_writes_and_both(occurrences: list[object]) -> None:
    modes = {syntax_identifier_access_modes(occurrence, {}) for occurrence in occurrences}  # type: ignore[arg-type]
    assert modes == {(True, False), (False, True), (True, True)}


def test_the_enclosing_procedural_block_with_a_cache_matches_the_plain_climb(occurrences: list[object]) -> None:
    cache: dict[object, object] = {}
    blocks = set()
    for occurrence in occurrences:
        expected = _plain_enclosing_block(occurrence)
        assert syntax_enclosing_procedural_block(occurrence) is expected
        assert syntax_enclosing_procedural_block(occurrence, cache) is expected
        assert syntax_enclosing_procedural_block(occurrence, cache) is expected
        blocks.add(id(expected))
    assert len(blocks) == 4  # three blocks, and the identifiers outside any block
