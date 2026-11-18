"""`file_signed`: the signedness slang gives an expression from its operands, the estimator's where the file has no record."""
from __future__ import annotations

from pathlib import Path

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.file_width_record import WidthInputs, file_width_record
from src.pkg.parser.parse import parse_file
from src.pkg.parser.syntax import simple_expression_width_and_signed
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.semantic.width_resolver import file_signed
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

MODULE = """
module top(input logic signed [7:0] a, input logic signed [7:0] b, input logic [7:0] u, output logic signed [7:0] o);
  assign o = a[3:0];
  assign o = a + b;
  assign o = a + u;
  assign o = (a == b);
  assign o = {a, b};
  assign o = 5;
endmodule
"""


def _sign(tmp_path: Path, snippet: str, with_record: bool = True) -> bool | None:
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
    assert found, f"no node with text {snippet!r}"
    raw, scope = found[-1]
    return file_signed(scope, raw, tree, simple_expression_width_and_signed)


def test_a_part_select_is_unsigned_whatever_its_operand_is(tmp_path: Path) -> None:
    assert _sign(tmp_path, "a[3:0]") is False


def test_a_sum_takes_its_sign_from_its_operands(tmp_path: Path) -> None:
    assert _sign(tmp_path, "a + b") is True
    assert _sign(tmp_path, "a + u") is False


def test_a_concatenation_is_unsigned(tmp_path: Path) -> None:
    assert _sign(tmp_path, "{a, b}") is False


def test_an_expression_in_parentheses_is_asked_through_the_expression_inside(tmp_path: Path) -> None:
    assert _sign(tmp_path, "(a == b)") is False


def test_an_unsized_literal_keeps_the_estimators_answer(tmp_path: Path) -> None:
    assert _sign(tmp_path, "5") == _sign(tmp_path, "5", with_record=False)


def test_without_a_record_the_estimator_answers(tmp_path: Path) -> None:
    assert _sign(tmp_path, "a[3:0]", with_record=False) is None
