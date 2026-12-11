"""`ExpressionTypeResolver`: the type a walk rule gets for an expression, from the estimator and the syntax."""
from __future__ import annotations

from pathlib import Path

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_file
from src.pkg.resolvers.expression_type_resolver import ExpressionTypeResolver, TypedExpression, WidthSource
from src.pkg.semantic.expr_type import WidthDetermination
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.walker import Walker

MODULE = """
module top #(parameter N = 5, parameter logic [3:0] T = 4'd1)(
    input logic signed [7:0] a, input logic signed [7:0] b, input logic [7:0] u, input logic [3:0] c4, input logic [15:0] c,
    output logic signed [7:0] o);
  assign o = a[3:0];
  assign o = a + b;
  assign o = u + c4;
  assign o = (a == b);
  assign o = {a, b};
  assign o = 5;
  assign o = u[0] ? u : 0;
  assign o = u[1] ? 0 : (u[2] ? u : 0);
  assign o = u[3] ? u : c4;
  assign o = u[4] ? 0 : 1;
endmodule
"""


def _typed(
    tmp_path: Path, snippet: str, *, kind: str | None = None, estimator=None, operand_of_operator: bool = False
) -> TypedExpression:
    path = tmp_path / "top.sv"
    path.write_bytes(MODULE.encode("utf-8"))
    tree = parse_file(path)
    found: list[tuple[object, object]] = []

    def on_node(vnode: object, ctx: object) -> None:
        raw = getattr(vnode, "raw", None)
        if raw is not None and str(raw).strip() == snippet and (kind is None or raw.kind.name == kind):
            found.append((raw, ctx.scope()))

    table = SymbolTable()
    table.set_current_file(str(path))
    Walker(dispatch).walk(tree.root, tree, Context(scope=table.global_scope), table, on_node=on_node)
    assert found, f"no node with text {snippet!r}"
    raw, scope = found[-1]  # the use comes after the declaration of the same name
    resolver = ExpressionTypeResolver()
    if estimator is None:
        return resolver.type_of(scope, raw, tree, operand_of_operator=operand_of_operator)
    return resolver.type_of(scope, raw, tree, estimator, operand_of_operator)


def test_the_estimator_answers_the_width_and_says_so(tmp_path: Path) -> None:
    typed = _typed(tmp_path, "u + c4")

    assert (typed.width, typed.source) == (8, WidthSource.ESTIMATOR_DEFAULTS)


def test_an_expression_the_estimator_cannot_size_has_an_unknown_source(tmp_path: Path) -> None:
    typed = _typed(tmp_path, "5", kind="IntegerLiteralExpression")

    assert (typed.width, typed.source) == (None, WidthSource.UNKNOWN)


def test_the_estimator_given_answers(tmp_path: Path) -> None:
    typed = _typed(tmp_path, "u + c4", estimator=lambda _scope, _expr, _tree: (99, True))

    assert (typed.width, typed.signed, typed.source) == (99, True, WidthSource.ESTIMATOR_DEFAULTS)


def test_a_literal_with_no_width_of_its_own_adapts(tmp_path: Path) -> None:
    assert _typed(tmp_path, "5", kind="IntegerLiteralExpression").type.determination is WidthDetermination.ADAPTS


def test_an_operator_expression_takes_the_width_its_context_wants(tmp_path: Path) -> None:
    assert _typed(tmp_path, "a + b").type.determination is WidthDetermination.CONTEXT


def test_a_select_and_a_concatenation_have_a_width_of_their_own(tmp_path: Path) -> None:
    assert _typed(tmp_path, "a[3:0]").type.determination is WidthDetermination.SELF
    assert _typed(tmp_path, "{a, b}").type.determination is WidthDetermination.SELF


def test_an_expression_in_parentheses_is_typed_like_the_expression_inside(tmp_path: Path) -> None:
    assert _typed(tmp_path, "(a == b)").signed == _typed(tmp_path, "a == b").signed


def test_a_conditional_with_a_widthless_literal_arm_has_the_other_arms_width_as_a_floor(tmp_path: Path) -> None:
    typed = _typed(tmp_path, "u[0] ? u : 0")

    assert typed.width is None
    assert typed.type.lower_bound == 8
    assert typed.type.exceeds(4)
    assert not typed.type.exceeds(8)


def test_a_nested_conditional_passes_the_floor_up(tmp_path: Path) -> None:
    assert _typed(tmp_path, "u[1] ? 0 : (u[2] ? u : 0)").type.lower_bound == 8


def test_a_conditional_whose_arms_all_have_widths_has_a_width_and_no_floor(tmp_path: Path) -> None:
    typed = _typed(tmp_path, "u[3] ? u : c4")

    assert typed.width == 8
    assert typed.type.lower_bound is None


def test_a_conditional_of_only_widthless_literals_has_no_floor(tmp_path: Path) -> None:
    typed = _typed(tmp_path, "u[4] ? 0 : 1")

    assert typed.width is None
    assert typed.type.lower_bound is None
