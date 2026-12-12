"""The constant an entry holds is the value the expression has in its instance, whether or not the compiler kept it.

The compiler keeps a value on an expression only when something evaluated it, and what evaluates it differs between a
whole-set compilation and the replay of one file. The recorder asks for the value itself, so both give one answer. Each
test names the expression by its text and reads the entry the combination holds.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.elaboration.module_combos import ExpressionEntry, ModuleCombosRecord
from src.pkg.elaboration.width_walker import build_elaborated_widths
from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason as Reason
from tests.support.width_site_helpers import write

SHIFT = """module sc #(parameter int P = 3)(input logic [7:0] r, output logic [7:0] y);
  localparam int L = 2;
  always_comb y = r + (8'(L) << 1);
endmodule
module top(input logic [7:0] r, output logic [7:0] y);
  sc #(.P(5)) u (.r(r), .y(y));
endmodule
"""


def _entries(tmp_path: Path, text: str) -> dict[str, ExpressionEntry]:
    """The entry of each recorded expression of module `sc`, named by its text."""
    path = write(tmp_path, "c.sv", text)
    record = build_elaborated_widths([path], with_combos=True).combos
    assert isinstance(record, ModuleCombosRecord)
    (found,) = [found for key, found in record.modules.items() if key.name == "sc"]
    source = path.read_text(encoding="utf-8")
    (combination,) = found.combinations
    return {source[key[0].start : key[0].end]: entry for entries in combination.scopes.values() for key, entry in entries.items()}


def test_a_shift_of_constants_has_the_value_the_compiler_did_not_keep(tmp_path: Path) -> None:
    entries = _entries(tmp_path, SHIFT)

    assert entries["8'(L) << 1"][2] == 4


def test_an_unsized_literal_has_its_value(tmp_path: Path) -> None:
    entries = _entries(tmp_path, SHIFT)

    assert entries["1"][2] == 1


def test_an_expression_that_reads_a_variable_has_no_value(tmp_path: Path) -> None:
    entries = _entries(tmp_path, SHIFT)

    assert entries["r + (8'(L) << 1)"][2] is None


WHY = """module sc #(parameter logic [3:0] X = 4'bx01x, parameter int N = 4)(input logic [7:0] r, output logic [7:0] y);
  logic [7:0] t;
  always_comb begin
    t = r << N;
    y = t << X;
  end
endmodule
module top(input logic [7:0] r, output logic [7:0] y);
  sc u (.r(r), .y(y));
endmodule
"""


def test_a_runtime_value_says_it_is_not_constant(tmp_path: Path) -> None:
    entry = _entries(tmp_path, WHY)["r"]

    assert (entry.constant, entry.missing) == (None, Reason.NOT_CONSTANT)


def test_a_constant_with_an_x_digit_says_it_is_unfoldable(tmp_path: Path) -> None:
    entry = _entries(tmp_path, WHY)["X"]

    assert (entry.constant, entry.missing) == (None, Reason.UNFOLDABLE)


def test_an_expression_with_a_value_has_no_reason(tmp_path: Path) -> None:
    entry = _entries(tmp_path, WHY)["N"]

    assert (entry.constant, entry.missing) == (4, None)
