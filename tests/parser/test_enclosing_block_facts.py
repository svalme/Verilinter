"""The nearest-block answers give what the climbs they replaced gave.

`_old_comb_climb` is the walk of `enclosing_combinational_style_always_block` before it read the nearest block, copied
here as the reference. It is compared on every position the two rules that ask the question reach, in a design with
combinational, clocked, latch, initial and final blocks, subroutines, a generate region and plain module items. The module
fact is compared with a parent climb on every node of the same design."""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from src.pkg.parser.node_access import kind_of
from src.pkg.parser.parse import parse_text
from src.pkg.parser.syntax import is_combinational_style_always_block, syntax_children, syntax_enclosing_module
from src.pkg.parser.syntax_kinds import MODULE_DECLARATION_KIND
from src.pkg.rules.combinational_logic import no_nonblocking_comb
from src.pkg.rules.sequential_logic import no_blocking_sequential_logic

SOURCE = """
module top(input logic clk, input logic c, input logic [3:0] a, output logic [3:0] y);
  logic [3:0] r, s, t, u, w;
  function automatic logic [3:0] f(input logic [3:0] x);
    logic [3:0] q;
    q = x;
    return q;
  endfunction
  genvar g;
  for (g = 0; g < 2; g = g + 1) begin : gen
    always_comb begin
      if (c) r[g] = a[g]; else r[g] = 1'b0;
    end
    always @(posedge clk) s[g] <= a[g];
  end
  always_comb begin
    if (c) begin
      if (a[0]) t = a; else t = 4'd1;
    end
    u = f(t);
  end
  always @* begin
    w = a;
    if (c) w = w + 1;
  end
  always @(a or c) begin
    y = a;
  end
  always @(posedge clk) begin
    if (c) begin
      r = a;
      if (a[1]) s <= a;
    end
    t <= f(a);
  end
  always_latch if (c) u = a;
  initial begin
    w = 4'd0;
    if (c) w = 4'd1;
  end
  final begin
    u = 4'd0;
  end
  assign y = r | s;
endmodule

module second(input logic clk, input logic [1:0] d, output logic [1:0] q);
  always_ff @(posedge clk) q <= d;
endmodule
"""


def _old_comb_climb(ctx: object):
    block_frame = getattr(ctx, "block_frame", None)
    ctx_data = getattr(ctx, "data", None)
    cached = ctx_data.get("comb_always_block") if isinstance(ctx_data, dict) else None
    for ancestor in ctx.iter_ancestors():
        if block_frame is not None and block_frame.block_raw is ancestor.raw:
            if block_frame.is_comb:
                return ancestor
            continue
        if isinstance(cached, tuple) and len(cached) == 2 and cached[0] is ancestor.raw:
            if cached[1]:
                return ancestor
            continue
        if is_combinational_style_always_block(ancestor.raw):
            return ancestor
    return None


def test_the_block_query_answers_as_the_climb_did(tmp_path: Path, monkeypatch) -> None:
    design = tmp_path / "design.sv"
    design.write_bytes(SOURCE.encode("utf-8"))
    pairs: list[tuple[object, object]] = []

    def wrap(real):
        def both(ctx):
            new = real(ctx)
            pairs.append((new, _old_comb_climb(ctx)))
            return new
        return both

    monkeypatch.setattr(no_nonblocking_comb, "enclosing_combinational_style_always_block", wrap(no_nonblocking_comb.enclosing_combinational_style_always_block))
    monkeypatch.setattr(
        no_blocking_sequential_logic,
        "enclosing_combinational_style_always_block",
        wrap(no_blocking_sequential_logic.enclosing_combinational_style_always_block),
    )
    analyze([design], jobs=1, use_cache=False)

    assert len(pairs) >= 8
    assert all(new is old for new, old in pairs)
    assert any(new is None for new, _old in pairs) and any(new is not None for new, _old in pairs)


def _modules_above(node: object) -> object | None:
    parent = getattr(node, "parent", None)
    while parent is not None:
        if kind_of(parent) == MODULE_DECLARATION_KIND:
            return parent
        parent = getattr(parent, "parent", None)
    return None


def test_the_module_fact_answers_as_a_parent_climb_does() -> None:
    root = parse_text(SOURCE).root
    cache: dict[object, object] = {}
    nodes, pending = [], [root]
    while pending:
        node = pending.pop()
        nodes.append(node)
        pending.extend(syntax_children(node))

    assert len(nodes) > 100
    for node in nodes:
        expected = _modules_above(node)
        assert syntax_enclosing_module(node, None) is expected
        assert syntax_enclosing_module(node, cache) is expected
        assert syntax_enclosing_module(node, cache) is expected
    assert {id(syntax_enclosing_module(node, cache)) for node in nodes} - {id(None)}
    assert len({id(syntax_enclosing_module(node, cache)) for node in nodes}) == 3  # two modules and the file level
