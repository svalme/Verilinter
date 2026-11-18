"""`file_width_and_signed`: the file's slang width for a self-determined expression, the estimator's otherwise."""
from __future__ import annotations

from pathlib import Path

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.file_width_record import WidthInputs, file_width_record
from src.pkg.parser.parse import parse_file
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.semantic.width_resolver import file_width_and_signed
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

MODULE = """
module top #(parameter N = 5)(input logic [7:0] a, input logic [3:0] b, input logic [15:0] c, output logic o);
  typedef enum logic [3:0] {E0, E1} e_t;
  typedef enum {D0, D1} d_t;
  assign o = a == E1;
  assign o = a == D1;
  assign o = a == N;
  assign o = c == a + b;
  assign o = a == 16'(b);
endmodule
"""


def _answer(tmp_path: Path, snippet: str, with_record: bool = True, kind: str | None = None) -> tuple[int | None, bool | None]:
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
    return file_width_and_signed(scope, raw, tree)


def test_a_name_has_the_width_slang_gives_it(tmp_path: Path) -> None:
    assert _answer(tmp_path, "E1", kind="IdentifierName")[0] == 4


def test_a_cast_has_the_width_of_its_type(tmp_path: Path) -> None:
    assert _answer(tmp_path, "16'(b)")[0] == 16


def test_an_enum_member_with_no_base_type_is_an_int(tmp_path: Path) -> None:
    assert _answer(tmp_path, "D1", kind="IdentifierName")[0] == 32


def test_a_parameter_with_no_type_and_no_range_stays_unsized(tmp_path: Path) -> None:
    assert _answer(tmp_path, "N", kind="IdentifierName")[0] is None


def test_an_operator_expression_keeps_the_estimators_width(tmp_path: Path) -> None:
    # slang types `a + b` at the 16 bits `c` wants; its own width is the wider operand's.
    assert _answer(tmp_path, "a + b")[0] == 8


def test_without_a_record_the_estimator_answers(tmp_path: Path) -> None:
    assert _answer(tmp_path, "E1", with_record=False, kind="IdentifierName")[0] is None
    assert _answer(tmp_path, "a + b", with_record=False)[0] == 8
