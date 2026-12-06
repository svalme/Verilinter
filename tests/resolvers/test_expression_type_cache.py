"""Cached-versus-uncached equivalence and lazy-estimator behavior for `ExpressionTypeResolver` and `WidthSourceResolver`."""
from __future__ import annotations

import gc
import weakref
from pathlib import Path

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.elaboration.file_width_record import WidthInputs, file_width_record
from src.pkg.parser.parse import parse_file
from src.pkg.analysis.expressions.width_estimators import natural_expression_width_and_signed, simple_expression_width_and_signed
from src.pkg.resolvers.expression_type_resolver import ExpressionTypeResolver, expression_type_resolver_of
from src.pkg.resolvers.width_source_resolver import WidthSource, WidthSourceResolver
from src.pkg.rules.width_and_signedness.operand import classify_operand
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

DESIGN = """
`define PICK_A a
module top #(parameter N = 5, parameter logic [3:0] T = 4'd1)(
  input logic signed [7:0] a,
  input logic [7:0] u,
  input logic [3:0] c4,
  output logic signed [7:0] o
);
  typedef enum logic [3:0] {E0, E1} e_t;
  typedef enum {D0, D1} d_t;
  assign o = a;
  assign o = a[3:0];
  assign o = {c4, c4};
  assign o = 8'(c4);
  assign o = a + u;
  assign o = (a == u);
  assign o = u[0] ? u : 0;
  assign o = E1;
  assign o = D1;
  assign o = N;
  assign o = T;
  assign o = `PICK_A;
  if (0) begin : gen_off
    assign o = u;
  end
endmodule
"""


def _walk_design(tmp_path: Path, source: str = DESIGN) -> tuple[object, object, list[tuple[object, object]]]:
    path = tmp_path / "top.sv"
    path.write_bytes(source.encode("utf-8"))
    tree = parse_file(path)
    table = SymbolTable()
    table.set_current_file(str(path))
    table.set_width_record(file_width_record(path, WidthInputs((), "run")))
    collected: list[tuple[object, object]] = []

    def on_node(vnode: object, ctx: object) -> None:
        raw = getattr(vnode, "raw", None)
        if raw is not None:
            collected.append((raw, ctx.scope()))

    Walker(dispatch).walk(tree.root, tree, Context(scope=table.global_scope), table, on_node=on_node)
    return tree, table, collected


def test_cached_and_uncached_type_of_and_classify_operand_match_on_every_node(tmp_path: Path) -> None:
    tree, _table, collected = _walk_design(tmp_path)
    shared_cache: dict[object, object] = {}

    for raw, scope in collected:
        plain_resolver = expression_type_resolver_of(scope)
        cached_resolver = expression_type_resolver_of(scope, cache=shared_cache)
        for estimator in (simple_expression_width_and_signed, natural_expression_width_and_signed):
            for operand_of_op in (False, True):
                plain = plain_resolver.type_of(scope, raw, tree, estimator, operand_of_operator=operand_of_op)
                first = cached_resolver.type_of(scope, raw, tree, estimator, operand_of_operator=operand_of_op)
                second = cached_resolver.type_of(scope, raw, tree, estimator, operand_of_operator=operand_of_op)
                assert first == plain
                assert second == plain

        for use_fw in (False, True):
            op_plain = classify_operand(scope, raw, tree, use_file_widths=use_fw)
            op_first = classify_operand(scope, raw, tree, use_file_widths=use_fw, cache=shared_cache)
            op_second = classify_operand(scope, raw, tree, use_file_widths=use_fw, cache=shared_cache)
            assert op_first is op_second
            assert (op_first.kind, op_first.value, op_first.width, op_first.signed, op_first.origin) == (
                op_plain.kind,
                op_plain.value,
                op_plain.width,
                op_plain.signed,
                op_plain.origin,
            )


def test_elaborated_self_determined_expression_skips_estimator_while_operator_and_fallback_call_it_once(
    tmp_path: Path,
) -> None:
    tree, table, collected = _walk_design(tmp_path)

    def find_last(snippet: str, kind: str | None = None) -> tuple[object, object]:
        matches = [
            (raw, scope)
            for raw, scope in collected
            if str(raw).strip() == snippet and (kind is None or raw.kind.name == kind)
        ]
        assert matches, (snippet, kind)
        return matches[-1]

    # Self-determined elaborated expressions: estimator is never invoked.
    for snippet, kind in (
        ("a[3:0]", "IdentifierSelectName"),
        ("{c4, c4}", "ConcatenationExpression"),
        ("8'(c4)", "CastExpression"),
        ("E1", "IdentifierName"),
        ("T", "IdentifierName"),
    ):
        raw, scope = find_last(snippet, kind)
        calls = 0

        def spy(s: object, e: object, t: object) -> tuple[int | None, bool | None]:
            nonlocal calls
            calls += 1
            return simple_expression_width_and_signed(s, e, t)

        typed = ExpressionTypeResolver(table.global_scope.width_record).type_of(scope, raw, tree, spy)
        assert typed.source is WidthSource.ELABORATED, (snippet, kind, typed)
        assert calls == 0, (snippet, calls)

    # Operator expression (`a + u`), FROM_VALUE parameter (`N`), and macro (`PICK_A`): estimator runs once.
    for snippet, kind in (("a + u", "AddExpression"), ("N", "IdentifierName")):
        raw, scope = find_last(snippet, kind)
        calls = 0

        def spy_needed(s: object, e: object, t: object) -> tuple[int | None, bool | None]:
            nonlocal calls
            calls += 1
            return natural_expression_width_and_signed(s, e, t)

        ExpressionTypeResolver(table.global_scope.width_record).type_of(scope, raw, tree, spy_needed)
        assert calls == 1, (snippet, calls)


def test_width_source_resolver_default_still_populates_estimator_fields(tmp_path: Path) -> None:
    tree, table, collected = _walk_design(tmp_path)
    raw, scope = [(r, s) for r, s in collected if str(r).strip() == "a[3:0]"][-1]

    with_est = WidthSourceResolver(table.global_scope.width_record).resolve(scope, raw, tree)
    without_est = WidthSourceResolver(table.global_scope.width_record).resolve(scope, raw, tree, need_estimator=False)

    assert with_est.source is WidthSource.ELABORATED
    assert with_est.width == 4
    assert with_est.estimator_width == 4
    assert without_est.source is WidthSource.ELABORATED
    assert without_est.width == 4
    assert without_est.estimator_width is None


def test_cached_operand_and_type_entries_create_no_reference_cycle_on_module_cache(tmp_path: Path) -> None:
    tree, _table, collected = _walk_design(tmp_path)
    raw, scope = [(r, s) for r, s in collected if str(r).strip() == "a[3:0]"][-1]

    class _Sentinel:
        pass

    sentinel = _Sentinel()
    ref = weakref.ref(sentinel)
    shared_cache: dict[object, object] = {"__sentinel__": sentinel}
    del sentinel

    operand = classify_operand(scope, raw, tree, use_file_widths=True, cache=shared_cache)
    _ = operand.width, operand.origin
    expression_type_resolver_of(scope, cache=shared_cache).type_of(scope, raw, tree)
    del operand

    was_enabled = gc.isenabled()
    gc.disable()
    try:
        del shared_cache
        # Refcounting alone must free `shared_cache` immediately on module exit without waiting for cyclic GC.
        assert ref() is None
    finally:
        if was_enabled:
            gc.enable()
