"""Cached-versus-uncached equivalence of block-local temporary and latch queries.

`is_block_local_temporary`, `block_local_conditional_targets` and `has_latch_pattern` must produce the exact same
answers whether called with a shared module cache (cold or warm) or with `cache=None`, including across multiple
combinational blocks in one module, nested module declarations, ports, outside reads/writes, reads before writes and
nested unconditional writes.
"""
from __future__ import annotations

import pytest

from src.pkg.parser._syntax_queries.procedural.latch import (
    block_local_conditional_targets,
    conditionally_assigned_names,
    has_latch_pattern,
)
from src.pkg.parser._syntax_queries.procedural.temporaries import is_block_local_temporary
from src.pkg.parser.parse import parse_text
from src.pkg.parser.syntax_kinds import ALWAYS_COMB_BLOCK_KIND
from src.pkg.parser.traversal.preorder import preorder
from src.pkg.parser._syntax_queries.shared import raw_node_children


def _always_comb_blocks(tree: object) -> list[object]:
    return [
        node
        for node in preorder(getattr(tree, "root", None), raw_node_children)
        if getattr(node, "kind", None) == ALWAYS_COMB_BLOCK_KIND
    ]


CASES: list[tuple[str, str]] = [
    (
        "scratch_port_outside_read_and_read_before_write",
        """
module top(
  input logic sel,
  input logic [3:0] a,
  output logic [3:0] out_port,
  output logic [3:0] y
);
  logic [3:0] tmp_ok, tmp_rbw, ext_read, ext_write, nested_ok;
  always_comb begin
    y = 4'd0;
    if (sel) begin
      tmp_ok = a;
      y = tmp_ok;
      nested_ok = a;
      begin
        y = y + nested_ok;
      end
      y = tmp_rbw;
      tmp_rbw = a;
      ext_read = a;
      ext_write = a;
      out_port = a;
    end
  end
  logic [3:0] sink;
  assign sink = ext_read;
  always_comb begin
    ext_write = 4'd1;
  end
endmodule
""",
    ),
    (
        "multiple_blocks_sharing_one_module",
        """
module top(input logic sel, input logic [3:0] a, output logic [3:0] y1, output logic [3:0] y2);
  logic [3:0] scratch_a, scratch_b, shared_sig;
  always_comb begin
    y1 = 4'd0;
    if (sel) begin
      scratch_a = a;
      y1 = scratch_a;
      shared_sig = a;
    end
  end
  always_comb begin
    y2 = 4'd0;
    if (sel) begin
      scratch_b = a + shared_sig;
      y2 = scratch_b;
    end
  end
endmodule
""",
    ),
    (
        "nested_module_cache_isolation",
        """
module outer(input logic sel, input logic [3:0] a, output logic [3:0] y);
  logic [3:0] shared_name;
  always_comb begin
    y = 4'd0;
    if (sel) begin
      shared_name = a;
      y = shared_name;
    end
  end
  module inner(input logic sel_i, input logic [3:0] a_i, output logic [3:0] shared_name);
    always_comb begin
      if (sel_i) begin
        shared_name = a_i;
      end
    end
  endmodule
endmodule
""",
    ),
]


@pytest.mark.parametrize(("name", "source"), CASES, ids=[case[0] for case in CASES])
def test_cached_and_uncached_temporaries_and_latch_answers_match(name: str, source: str) -> None:
    tree = parse_text(source)
    blocks = _always_comb_blocks(tree)
    assert blocks
    shared_cache: dict[object, object] = {}

    for block in blocks:
        stmt = getattr(block, "statement", None)
        assert stmt is not None
        uncached_names = conditionally_assigned_names(stmt)
        cached_names = conditionally_assigned_names(stmt, cache=shared_cache)
        assert cached_names == uncached_names

        for var_name in sorted(uncached_names):
            plain = is_block_local_temporary(block, var_name, cache=None)
            warm_first = is_block_local_temporary(block, var_name, cache=shared_cache)
            warm_second = is_block_local_temporary(block, var_name, cache=shared_cache)
            assert warm_first == plain
            assert warm_second == plain

        plain_temps = block_local_conditional_targets(block, stmt, cache=None)
        cached_temps = block_local_conditional_targets(block, stmt, cache=shared_cache)
        assert cached_temps == plain_temps

        assert has_latch_pattern(stmt, cache=shared_cache) == has_latch_pattern(stmt, cache=None)
        assert has_latch_pattern(stmt, cached_temps, cache=shared_cache) == has_latch_pattern(
            stmt, plain_temps, cache=None
        )


def test_nested_module_port_is_not_masked_by_outer_module_index() -> None:
    tree = parse_text(CASES[2][1])
    blocks = _always_comb_blocks(tree)
    assert len(blocks) == 2
    outer_block, inner_block = blocks
    shared_cache: dict[object, object] = {}

    # In `outer`, `shared_name` is a block-local temporary (read only after write in `outer_block`,
    # and the inner module declaration is its own module). In `inner`, `shared_name` is an output port.
    assert is_block_local_temporary(outer_block, "shared_name", cache=shared_cache) is is_block_local_temporary(
        outer_block, "shared_name", cache=None
    )
    assert is_block_local_temporary(inner_block, "shared_name", cache=shared_cache) is False
    assert is_block_local_temporary(inner_block, "shared_name", cache=None) is False
