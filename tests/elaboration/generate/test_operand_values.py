"""An operand of a generate condition that is neither a bare name nor a literal has the width, sign and value slang gives it.

slang keeps no expression for such an operand, so the recorder asks the compiler about its syntax in the scope that holds the
construct (see `elaboration/generate/operand_values.py`). Each test names the operand by its text.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.elaboration.combos.model import ExpressionEntry
from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason as Reason
from tests.elaboration.generate.test_conditions import _entries
from tests.support.assignment_width_helpers import _diagnostics

COMPARISON = "COMPARISON_WIDTH_MISMATCH"

LOOP_BOUND = """module gc #(parameter int N = 4)(output logic [7:0] y);
  for (genvar q = 0; q + 1 < N; q++) begin : loop
    assign y[q] = 1'b1;
  end
endmodule
module top(output logic [7:0] y);
  gc u (.y(y));
endmodule
"""

LOOP_BODY = """module gc #(parameter int N = 4)(output logic [3:0] y);
  for (genvar q = 0; q < 3; q++) begin : loop
    if (q + N == 5) begin : hit
      assign y[q] = 1'b1;
    end
  end
endmodule
module top(output logic [3:0] y);
  gc u (.y(y));
endmodule
"""


def _module(condition: str, body: str = "") -> str:
    return (
        "module gc #(parameter logic [3:0] P = 4'd3, parameter int N = 4)(output logic y);\n"
        f"  localparam logic [7:0] K = 8'd9;\n{body}"
        f"  if ({condition}) begin : gen\n    assign y = 1'b1;\n  end else begin : alt\n    assign y = 1'b0;\n  end\nendmodule\n"
        "module top(output logic y);\n  gc u (.y(y));\nendmodule\n"
    )


def test_a_system_call_has_the_type_and_value_the_compiler_gives_it(tmp_path: Path) -> None:
    (entries,) = _entries(tmp_path, _module("P == $clog2(N)"), "gc")

    assert entries[":$clog2(N)"] == ExpressionEntry(32, True, 2, False)


def test_a_select_of_a_localparam_has_the_width_of_the_selected_part(tmp_path: Path) -> None:
    (entries,) = _entries(tmp_path, _module("K[3:0] == 4'd9"), "gc")

    assert entries[":K[3:0]"] == ExpressionEntry(4, False, 9, False)


def test_arithmetic_on_parameters_has_the_value_of_the_instance(tmp_path: Path) -> None:
    (entries,) = _entries(tmp_path, _module("N - 2 == 2"), "gc")

    assert entries[":N - 2"] == ExpressionEntry(32, True, 2, False)


def test_a_constant_wider_than_64_bits_has_a_width_and_no_value(tmp_path: Path) -> None:
    body = "  localparam logic [127:0] BIG = 128'h1_0000_0000_0000_0000;\n"
    (entries,) = _entries(tmp_path, _module("BIG + 128'd1 == 128'd6", body), "gc")

    assert entries[":BIG + 128'd1"] == ExpressionEntry(128, False, None, False, Reason.UNFOLDABLE)


def test_a_constant_of_128_bits_that_fits_in_64_has_its_value(tmp_path: Path) -> None:
    body = "  localparam logic [127:0] BIG = 128'd5;\n"
    (entries,) = _entries(tmp_path, _module("BIG + 128'd1 == 128'd6", body), "gc")

    assert entries[":BIG + 128'd1"] == ExpressionEntry(128, False, 6, False)


def test_an_operand_of_a_loop_bound_that_reads_the_genvar_has_no_single_value(tmp_path: Path) -> None:
    (entries,) = _entries(tmp_path, LOOP_BOUND, "gc")

    assert entries[":q + 1"] == ExpressionEntry(32, True, None, False, Reason.CONFLICTING)


def test_an_operand_in_a_loop_body_has_the_value_of_the_iteration_that_holds_it(tmp_path: Path) -> None:
    (entries,) = _entries(tmp_path, LOOP_BODY, "gc")

    assert entries["loop[0]:q + N"] == ExpressionEntry(32, True, 4, False)


def test_a_comparison_with_a_system_call_in_a_generate_condition_is_judged() -> None:
    assert len(_diagnostics(_module("P == $clog2(N)"), COMPARISON)) == 1


def test_a_comparison_with_a_select_in_a_generate_condition_is_judged() -> None:
    assert len(_diagnostics(_module("K[3:0] == 8'd9"), COMPARISON)) == 1


def test_a_comparison_of_equal_widths_in_a_generate_condition_is_not_reported() -> None:
    assert _diagnostics(_module("K[3:0] == 4'd9"), COMPARISON) == []


def test_an_operand_written_through_a_macro_has_the_entry_of_its_expansion(tmp_path: Path) -> None:
    text = "`define LOG_N $clog2(N)\n" + _module("P == `LOG_N")
    (entries,) = _entries(tmp_path, text, "gc")

    assert ExpressionEntry(32, True, 2, False) in entries.values()


def test_a_comparison_with_a_macro_operand_is_judged_with_the_expansion_width(tmp_path: Path) -> None:
    text = "`define LOG_N $clog2(N)\n" + _module("P == `LOG_N")

    assert len(_diagnostics(text, COMPARISON)) == 1
