"""`file_width_and_signed` asks the estimator it is given where the file's record has no answer."""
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
module top(input logic [7:0] a, input logic [3:0] b, input logic [15:0] c, output logic o);
  assign o = c == a + b;
endmodule
"""

def test_the_given_estimator_answers_where_the_record_does_not(tmp_path: Path) -> None:
    path = tmp_path / "top.sv"
    path.write_bytes(MODULE.encode("utf-8"))
    tree = parse_file(path)
    found: list[tuple[object, object]] = []

    def on_node(vnode: object, ctx: object) -> None:
        raw = getattr(vnode, "raw", None)
        if raw is not None and str(raw).strip() == "a + b":
            found.append((raw, ctx.scope()))

    table = SymbolTable()
    table.set_current_file(str(path))
    table.set_width_record(file_width_record(path, WidthInputs((), "run")))
    Walker(dispatch).walk(tree.root, tree, Context(scope=table.global_scope), table, on_node=on_node)
    raw, scope = found[-1]

    assert file_width_and_signed(scope, raw, tree, lambda _scope, _expr, _tree: (99, True)) == (99, True)
