"""`ExpressionTypeResolver`: the type a walk rule gets for an expression, from slang's file record or the estimator."""
from __future__ import annotations

from pathlib import Path

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.elaboration.file_width_record import WidthInputs, file_width_record
from src.pkg.parser.parse import parse_file
from src.pkg.parser.elaboration.type_origin import TypeOrigin
from src.pkg.semantic.expr_type import WidthDetermination
from src.pkg.resolvers.expression_type_resolver import ExpressionTypeResolver, TypedExpression, expression_type_resolver_of
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.resolvers.width_source_resolver import WidthSource
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

MODULE = """
module top #(parameter N = 5, parameter logic [3:0] T = 4'd1)(
    input logic signed [7:0] a, input logic signed [7:0] b, input logic [7:0] u, input logic [3:0] c4, input logic [15:0] c,
    output logic signed [7:0] o);
  typedef enum logic [3:0] {E0, E1} e_t;
  typedef enum {D0, D1} d_t;
  assign o = a[3:0];
  assign o = a + b;
  assign o = a + u;
  assign o = (a == b);
  assign o = {a, b};
  assign o = 5;
  assign o = c == u + c4;
  assign o = E1;
  assign o = D1;
  assign o = N;
  assign o = T;
  assign o = 16'(c4);
  assign o = 16'(c4) + c4;
  assign o = c4 * T;
  assign o = u[0] ? u : 0;
  assign o = u[1] ? 0 : (u[2] ? u : 0);
  assign o = u[3] ? u : c4;
  assign o = u[4] ? 0 : 1;
  assign o = u + 1;
  assign o = c4 * 3;
  assign o = 1 + 2;
endmodule
"""


def _resolve(tmp_path: Path, snippet: str):
    path = tmp_path / "top.sv"
    path.write_bytes(MODULE.encode("utf-8"))
    tree = parse_file(path)
    found: list[tuple[object, object]] = []

    def on_node(vnode: object, ctx: object) -> None:
        raw = getattr(vnode, "raw", None)
        if raw is not None and str(raw).strip() == snippet:
            found.append((raw, ctx.scope()))

    table = SymbolTable()
    table.set_current_file(str(path))
    table.set_width_record(file_width_record(path, WidthInputs((), "run")))
    Walker(dispatch).walk(tree.root, tree, Context(scope=table.global_scope), table, on_node=on_node)
    assert found, f"no node with text {snippet!r}"
    raw, scope = found[-1]
    return expression_type_resolver_of(scope), scope, tree, raw


def _typed(
    tmp_path: Path,
    snippet: str,
    *,
    with_record: bool = True,
    kind: str | None = None,
    estimator=None,
    operand_of_operator: bool = False,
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
    table.set_width_record(file_width_record(path, WidthInputs((), "run")) if with_record else None)
    Walker(dispatch).walk(tree.root, tree, Context(scope=table.global_scope), table, on_node=on_node)
    assert found, f"no node with text {snippet!r}"
    raw, scope = found[-1]  # the use comes after the declaration of the same name
    resolver = expression_type_resolver_of(scope)
    return resolver.type_of(scope, raw, tree) if estimator is None else resolver.type_of(scope, raw, tree, estimator)


def test_a_name_has_the_width_slang_gives_it_and_says_where_it_came_from(tmp_path: Path) -> None:
    typed = _typed(tmp_path, "E1", kind="IdentifierName")

    assert (typed.width, typed.source, typed.origin) == (4, WidthSource.ELABORATED, TypeOrigin.WRITTEN)


def test_an_enum_with_no_base_type_is_an_int_the_language_supplied(tmp_path: Path) -> None:
    typed = _typed(tmp_path, "D1", kind="IdentifierName")

    assert (typed.width, typed.signed, typed.origin) == (32, True, TypeOrigin.LANGUAGE_DEFAULT)


def test_a_parameter_with_no_type_and_no_range_has_no_width_of_its_own(tmp_path: Path) -> None:
    typed = _typed(tmp_path, "N", kind="IdentifierName")

    assert typed.width is None and typed.source is not WidthSource.ELABORATED


def test_a_parameter_written_with_a_type_has_that_width(tmp_path: Path) -> None:
    typed = _typed(tmp_path, "T", kind="IdentifierName")

    assert (typed.width, typed.origin) == (4, TypeOrigin.WRITTEN)


def test_a_cast_has_the_width_of_its_type(tmp_path: Path) -> None:
    assert _typed(tmp_path, "16'(c4)").width == 16


def test_an_operator_expression_keeps_the_estimators_width_and_is_context_determined(tmp_path: Path) -> None:
    # slang types `u + c4` at the 16 bits `c` wants; its own width is the wider operand's
    typed = _typed(tmp_path, "u + c4")

    assert typed.width == 8
    assert typed.type.determination is WidthDetermination.CONTEXT


def test_the_sign_of_an_expression_comes_from_its_operands(tmp_path: Path) -> None:
    assert _typed(tmp_path, "a[3:0]").signed is False
    assert _typed(tmp_path, "a + b").signed is True
    assert _typed(tmp_path, "a + u").signed is False
    assert _typed(tmp_path, "{a, b}").signed is False


def test_an_expression_in_parentheses_is_asked_through_the_expression_inside(tmp_path: Path) -> None:
    assert _typed(tmp_path, "(a == b)").signed is False


def test_a_literal_with_no_width_of_its_own_adapts_and_keeps_the_estimators_answer(tmp_path: Path) -> None:
    typed = _typed(tmp_path, "5", kind="IntegerLiteralExpression")
    plain = _typed(tmp_path, "5", with_record=False, kind="IntegerLiteralExpression")

    assert typed.type.determination is WidthDetermination.ADAPTS
    assert (typed.width, typed.signed) == (plain.width, plain.signed)


def test_without_a_record_the_estimator_answers(tmp_path: Path) -> None:
    assert _typed(tmp_path, "E1", with_record=False, kind="IdentifierName").width is None
    assert _typed(tmp_path, "u + c4", with_record=False).width == 8


def test_the_estimator_given_answers_where_the_record_does_not(tmp_path: Path) -> None:
    typed = _typed(tmp_path, "u + c4", estimator=lambda _scope, _expr, _tree: (99, True))

    assert (typed.width, typed.source) == (99, WidthSource.ESTIMATOR_DEFAULTS)


def test_a_type_resolver_without_a_record_says_so() -> None:
    assert ExpressionTypeResolver(None).has_record is False


def test_an_operator_expression_that_is_an_operand_has_no_sign_of_its_own_from_slang(tmp_path: Path) -> None:
    # in `c == u + c4`, slang types `u + c4` with the type propagated from its sibling; the sign of the sum alone is the estimator's
    inside = _typed(tmp_path, "a + b", operand_of_operator=True)
    alone = _typed(tmp_path, "a + b")

    assert alone.signed is True
    assert inside.signed == _typed(tmp_path, "a + b", with_record=False).signed


def test_a_name_that_is_an_operand_keeps_its_own_sign_from_slang(tmp_path: Path) -> None:
    assert _typed(tmp_path, "a[3:0]", operand_of_operator=True).signed is False


def _natural(tmp_path: Path, snippet: str, with_record: bool = True):
    path = tmp_path / "top.sv"
    path.write_bytes(MODULE.encode("utf-8"))
    tree = parse_file(path)
    found: list[tuple[object, object]] = []

    def on_node(vnode: object, ctx: object) -> None:
        raw = getattr(vnode, "raw", None)
        if raw is not None and str(raw).strip() == snippet:
            found.append((raw, ctx.scope()))

    table = SymbolTable()
    table.set_current_file(str(path))
    table.set_width_record(file_width_record(path, WidthInputs((), "run")) if with_record else None)
    Walker(dispatch).walk(tree.root, tree, Context(scope=table.global_scope), table, on_node=on_node)
    raw, scope = found[-1]
    return expression_type_resolver_of(scope).natural_width_and_signed(scope, raw, tree)


def test_the_capacity_of_arithmetic_is_built_from_the_widths_slang_gives_its_operands(tmp_path: Path) -> None:
    # the estimator does not size a cast, so without the record the sum has no capacity
    assert _natural(tmp_path, "16'(c4) + c4")[0] == 16
    assert _natural(tmp_path, "16'(c4) + c4", with_record=False)[0] is None


def test_a_constant_operand_adds_the_bits_of_its_value_not_of_its_type(tmp_path: Path) -> None:
    # T is declared 4 bits wide and holds 1, which takes one bit: 4 + 1, not 4 + 4
    assert _natural(tmp_path, "c4 * T")[0] == 5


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


def test_arithmetic_capacity_with_a_widthless_literal_is_unknown_but_has_a_floor(tmp_path: Path) -> None:
    resolver, scope, tree, raw = _resolve(tmp_path, "u + 1")

    assert resolver.natural_width_and_signed(scope, raw, tree)[0] is None
    assert resolver.natural_width_and_signed(scope, raw, tree, floor=True)[0] == 8


def test_a_product_floor_is_the_sum_of_the_known_operand_widths(tmp_path: Path) -> None:
    resolver, scope, tree, raw = _resolve(tmp_path, "c4 * 3")

    assert resolver.natural_width_and_signed(scope, raw, tree, floor=True)[0] == 4


def test_arithmetic_of_widthless_literals_only_has_no_floor(tmp_path: Path) -> None:
    resolver, scope, tree, raw = _resolve(tmp_path, "1 + 2")

    assert resolver.natural_width_and_signed(scope, raw, tree, floor=True)[0] is None
