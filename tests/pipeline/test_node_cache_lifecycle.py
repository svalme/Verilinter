"""Lifecycle and package-scope tests for container-scoped NodeCache instances.

Verifies three architectural properties:
1. Every top-level container (module, nested module, interface, package) owns a
   distinct NodeCache that is closed and cleared immediately on container exit
   during a streaming walk, and freed immediately by refcounting with cyclic GC
   disabled across the full rule suite.
2. Buffered walks (on_node=None) leave container caches open for post-walk rule
   runs, while streaming walks close open caches even if an exception unwinds.
3. Package declarations receive a NodeCache (without creating a ModuleFrame),
   eliminating repeated cache misses on assignment_record and width_mismatch
   while preserving exact equivalence with uncached evaluation.
"""
from __future__ import annotations

import gc
import weakref
from pathlib import Path

import pytest

from src.pkg.handlers.register_handlers import *  # noqa: F401, F403
from src.pkg.parser._syntax_queries.node_cache import NodeCache, extract_module_cache
from src.pkg.parser.parse import parse_file
from src.pkg.rules.register_rules import rule_runner
from src.pkg.rules.rule_selection import RuleSelection
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker
from src.pkg.workers import lint_single_tree
from tests.support.pass_counting import count_calls


MULTI_CONTAINER_SV = """\
package p_cache_test;
  localparam int W = 8;
  typedef logic [W-1:0] byte_t;

  function automatic byte_t combine(input byte_t a, input logic [3:0] b);
    byte_t tmp;
    tmp = a + b;
    if (tmp == b)
      combine = tmp;
    else
      combine = a;
  endfunction
endpackage

interface bus_if;
  logic [7:0] data;
  logic valid;
endinterface

module m_outer #(parameter int EN = 1) (
  input  logic       clk,
  input  logic       rst_n,
  input  logic [7:0] in_a,
  input  logic [3:0] in_b,
  output logic [7:0] out_y
);
  logic [7:0] comb_v, tmp_v;
  logic [1:0] state, next_state;

  module m_nested (
    input  logic [3:0] x,
    output logic [7:0] y
  );
    assign y = x;
  endmodule

  if (EN == 0) begin : g_off
    assign out_y = in_a;
  end else begin : g_on
    assign out_y = comb_v;
  end

  always_comb begin
    tmp_v = in_a;
    if (in_b == 4'd0)
      comb_v = tmp_v + in_b;
    else
      comb_v = tmp_v;
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n)
      state <= 2'd0;
    else
      state <= next_state;
  end

  always_comb begin
    next_state = state;
    case (state)
      2'd0: next_state = 2'd1;
      2'd1: next_state = 2'd0;
      default: next_state = 2'd0;
    endcase
  end
endmodule

module m_second (
  input  logic [7:0] a,
  output logic [3:0] b
);
  assign b = a;
endmodule
"""


def test_streaming_full_rule_suite_closes_and_frees_every_node_cache_without_gc(tmp_path: Path) -> None:
    sv = tmp_path / "multi_container.sv"
    sv.write_text(MULTI_CONTAINER_SV, encoding="utf-8")
    tree = parse_file(sv)

    closed_before_next_sibling: list[tuple[str, bool]] = []
    # Track container scope name -> weakref (not id(), because freed caches recycle addresses immediately).
    by_scope_name: dict[str, weakref.ref[NodeCache]] = {}

    class _ObservingRunner:
        def check(self, vnode: object, ctx: object, selection: object = None) -> list[dict]:
            cache = getattr(ctx, "node_cache", None)
            if isinstance(cache, NodeCache):
                scope_name = ctx.scope().name  # type: ignore[attr-defined]
                if scope_name in {"p_cache_test", "bus_if", "m_outer", "m_nested", "m_second"} and scope_name not in by_scope_name:
                    by_scope_name[scope_name] = weakref.ref(cache)
                    # When entering a later top-level sibling, earlier top-level caches must already be closed.
                    if scope_name == "m_second" and "m_outer" in by_scope_name:
                        outer = by_scope_name["m_outer"]()
                        closed_before_next_sibling.append(("m_outer", outer is None or outer.closed))
                    if scope_name == "m_outer" and "p_cache_test" in by_scope_name:
                        pkg = by_scope_name["p_cache_test"]()
                        closed_before_next_sibling.append(("p_cache_test", pkg is None or pkg.closed))
                    if scope_name == "m_nested" and "m_outer" in by_scope_name:
                        # Outer module's cache must stay open while walking its nested module.
                        outer = by_scope_name["m_outer"]()
                        assert outer is not None and not outer.closed and outer is not cache
            return rule_runner.check(vnode, ctx, selection)  # type: ignore[arg-type]

    was_enabled = gc.isenabled()
    gc.disable()
    try:
        lint_single_tree(
            file_name=str(sv),
            tree=tree,
            rule_selection=None,
            rule_runner_inst=_ObservingRunner(),
        )
        assert set(by_scope_name) == {"p_cache_test", "bus_if", "m_outer", "m_nested", "m_second"}
        assert closed_before_next_sibling and all(ok for _, ok in closed_before_next_sibling)
        # Every container cache must be freed by refcounting alone without waiting for cyclic GC.
        alive = [name for name, ref in by_scope_name.items() if ref() is not None]
        assert alive == [], f"NodeCache leaked past streaming walk with GC disabled: {alive}"
    finally:
        if was_enabled:
            gc.enable()


def test_buffered_walk_keeps_container_caches_open_for_post_walk_rules(tmp_path: Path) -> None:
    sv = tmp_path / "buffered.sv"
    sv.write_text(
        "package p_buf;\n"
        "  function automatic logic [7:0] f(input logic [3:0] x);\n"
        "    f = x;\n"
        "  endfunction\n"
        "endpackage\n"
        "module m_buf(input logic [3:0] a, output logic [7:0] y);\n"
        "  assign y = a;\n"
        "endmodule\n",
        encoding="utf-8",
    )
    tree = parse_file(sv)
    table = SymbolTable()
    table.set_current_file(str(sv))
    walker = Walker(dispatch)
    walker.walk(tree.root, tree, Context(scope=table.global_scope), table)

    caches = {
        ctx.scope().name: ctx.node_cache
        for _vnode, ctx in walker.results
        if isinstance(ctx.node_cache, NodeCache)
    }
    assert set(caches) >= {"p_buf", "m_buf"}
    assert all(not cache.closed for cache in caches.values())
    # Post-walk RuleRunner.run can still read and populate container caches.
    selection = RuleSelection(enabled_codes=frozenset({"ASSIGNMENT_WIDTH_MISMATCH"}))
    diags = rule_runner.run(walker.results, selection)
    assert len(diags) >= 1


def test_a_buffered_walk_and_a_streaming_walk_report_the_same_findings(tmp_path: Path) -> None:
    """The buffered walk keeps every container cache open for the rules that run afterwards and the streaming walk closes
    each one on exit; a helper that wrote to a cache after its container ended would change the findings of one of them
    or raise. All rules, a design with a package, an interface, nested and sibling modules."""
    sv = tmp_path / "walk_modes.sv"
    sv.write_text(MULTI_CONTAINER_SV, encoding="utf-8")

    def findings(diagnostics: list[dict]) -> list[tuple]:
        return sorted((d["code"], d.get("line"), d.get("column"), d.get("message")) for d in diagnostics)

    tree = parse_file(sv)
    table = SymbolTable()
    table.set_current_file(str(sv))
    walker = Walker(dispatch)
    walker.walk(tree.root, tree, Context(scope=table.global_scope), table)
    buffered = findings(rule_runner.run(walker.results, None))

    tree = parse_file(sv)
    table = SymbolTable()
    table.set_current_file(str(sv))
    streamed: list[dict] = []
    Walker(dispatch).walk(
        tree.root, tree, Context(scope=table.global_scope), table,
        on_node=lambda vnode, ctx: streamed.extend(rule_runner.check(vnode, ctx, None)),
    )

    assert buffered, "the design must give the comparison something to compare"
    assert findings(streamed) == buffered


def test_streaming_walk_closes_open_node_caches_on_exception(tmp_path: Path) -> None:
    sv = tmp_path / "abort.sv"
    sv.write_text("module m_abort(input logic a, output logic y); assign y = a; endmodule\n", encoding="utf-8")
    tree = parse_file(sv)
    table = SymbolTable()
    table.set_current_file(str(sv))
    walker = Walker(dispatch)
    captured: list[NodeCache] = []

    def failing_on_node(_vnode: object, ctx: Context) -> None:
        if isinstance(ctx.node_cache, NodeCache):
            captured.append(ctx.node_cache)
            raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        walker.walk(tree.root, tree, Context(scope=table.global_scope), table, on_node=failing_on_node)

    assert len(captured) == 1
    assert captured[0].closed
    assert len(captured[0]) == 0


def test_package_uses_node_cache_for_assignment_records_and_width_mismatch(tmp_path: Path) -> None:
    sv = tmp_path / "pkg_cache.sv"
    sv.write_text(
        "package p_work;\n"
        "  function automatic logic [7:0] calc(input logic [3:0] a, input logic [3:0] b);\n"
        "    logic [7:0] t1;\n"
        "    logic [7:0] t2;\n"
        "    logic [7:0] t3;\n"
        "    t1 = a;\n"
        "    t2 = b;\n"
        "    t3 = a + b;\n"
        "    calc = t1 + t2 + t3;\n"
        "  endfunction\n"
        "endpackage\n",
        encoding="utf-8",
    )
    tree = parse_file(sv)
    table = SymbolTable()
    table.set_current_file(str(sv))
    walker = Walker(dispatch)
    walker.walk(tree.root, tree, Context(scope=table.global_scope), table)

    pkg_pairs = [(v, c) for v, c in walker.results if c.scope().name == "p_work"]
    assert pkg_pairs
    # Packages get a NodeCache without pretending to be modules via ModuleFrame.
    assert all(isinstance(extract_module_cache(c), NodeCache) for _, c in pkg_pairs)
    assert all(c.module_frame is None for _, c in pkg_pairs)

    selection = RuleSelection(
        enabled_codes=frozenset({
            "ASSIGNMENT_WIDTH_MISMATCH",
            "ASSIGNMENT_TRUNCATION",
            "ASSIGNMENT_SIGNEDNESS_MISMATCH",
        })
    )

    def run_cached() -> list[dict]:
        return rule_runner.run(walker.results, selection)

    tracked = [
        "assignment_records.py:_build_record",
        "width_source_resolver.py:resolve",
    ]
    cached_counts = count_calls(run_cached, tracked)
    cached_diags = run_cached()
    # Second run over the same warm package cache should incur zero new record/width recomputations.
    second_counts = count_calls(run_cached, tracked)
    assert second_counts["assignment_records.py:_build_record"] == 0
    assert second_counts["width_source_resolver.py:resolve"] == 0

    # Compare against uncached contexts (node_cache=None): diagnostics must match and cached does strictly less work.
    uncached_pairs = [(v, c.with_node_cache(None)) for v, c in walker.results]
    uncached_counts = count_calls(lambda: rule_runner.run(uncached_pairs, selection), tracked)
    uncached_diags = rule_runner.run(uncached_pairs, selection)

    assert cached_counts["assignment_records.py:_build_record"] < uncached_counts["assignment_records.py:_build_record"]
    assert cached_counts["width_source_resolver.py:resolve"] < uncached_counts["width_source_resolver.py:resolve"]
    assert cached_diags == uncached_diags
