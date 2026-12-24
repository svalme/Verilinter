"""The operands of a generate condition or loop bound are recorded in the combination, in the scope that holds the construct.

slang keeps no expression for them, so the walk of a body never sees them; the recorder builds their entries from the syntax
and the instance's own values. Each test names the operand by its text and reads the entry the combination holds.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.elaboration.combos.model import ExpressionEntry, ModuleCombosRecord
from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason as Reason
from src.pkg.elaboration.width_walker import build_elaborated_widths
from tests.support.width_site_helpers import write


def _entries(tmp_path: Path, text: str, module: str) -> list[dict[str, tuple[str, tuple]]]:
    """For each combination of `module`, by scope: the entry of each recorded operand, named by its text."""
    path = write(tmp_path, "g.sv", text)
    record = build_elaborated_widths([path], with_combos=True).combos
    assert isinstance(record, ModuleCombosRecord)
    (found,) = [found for key, found in record.modules.items() if key.name == module]
    source = path.read_text(encoding="utf-8")
    return [
        {
            f"{scope}:{source[key[0].start:key[0].end]}": entry
            for scope, entries in combination.scopes.items()
            for key, entry in entries.items()
        }
        for combination in found.combinations
    ]


IF_GENERATE = """module gc #(parameter logic [3:0] P = 4'd1)(output logic y);
  if (P == 8'd3) begin : gen
    assign y = 1'b1;
  end else begin : alt
    assign y = 1'b0;
  end
endmodule
module top(output logic y);
  gc u (.y(y));
endmodule
"""


def test_a_name_in_a_generate_if_condition_has_the_width_sign_and_value_of_its_instance(tmp_path: Path) -> None:
    (entries,) = _entries(tmp_path, IF_GENERATE, "gc")

    assert entries[":P"] == ExpressionEntry(4, False, 1, False)


def test_a_sized_literal_in_a_generate_condition_has_its_size_sign_and_value(tmp_path: Path) -> None:
    (entries,) = _entries(tmp_path, IF_GENERATE, "gc")

    assert entries[":8'd3"] == ExpressionEntry(8, False, 3, False)


def test_a_signed_literal_in_a_generate_condition_reads_its_sign_and_negative_value(tmp_path: Path) -> None:
    text = IF_GENERATE.replace("8'd3", "4'sd9")  # 9 in four signed bits is -7

    (entries,) = _entries(tmp_path, text, "gc")

    assert entries[":4'sd9"] == ExpressionEntry(4, True, -7, False)


def test_an_if_and_its_else_record_the_condition_once_in_the_scope_that_holds_them(tmp_path: Path) -> None:
    (entries,) = _entries(tmp_path, IF_GENERATE, "gc")

    assert [name for name in entries if name.endswith(":P")] == [":P"]  # the scope of the construct is the module's own


def test_an_instance_that_overrides_the_parameter_has_its_value(tmp_path: Path) -> None:
    text = IF_GENERATE.replace("gc u (.y(y));", "gc #(.P(4'd3)) u (.y(y));")

    (entries,) = _entries(tmp_path, text, "gc")

    assert entries[":P"][2] == 3


def test_the_two_instances_of_different_values_are_two_combinations(tmp_path: Path) -> None:
    text = IF_GENERATE.replace(
        "gc u (.y(y));", "logic y2;\n  gc #(.P(4'd3)) u1 (.y(y));\n  gc #(.P(4'd5)) u2 (.y(y2));"
    )

    combos = _entries(tmp_path, text, "gc")

    assert sorted(entries[":P"][2] for entries in combos) == [3, 5]


def test_the_bounds_of_a_generate_loop_have_the_genvar_and_the_parameter(tmp_path: Path) -> None:
    text = """module gl #(parameter int unsigned N = 3)(output logic [7:0] y);
  for (genvar g = 0; g < N; g++) begin : gen
    assign y[g] = 1'b0;
  end
endmodule
module top(output logic [7:0] y);
  gl u (.y(y));
endmodule
"""

    (entries,) = _entries(tmp_path, text, "gl")

    assert entries[":N"] == ExpressionEntry(32, False, 3, False)
    assert entries[":g"] == ExpressionEntry(32, True, None, False, Reason.CONFLICTING)  # a genvar is a signed integer and has another value in each iteration


def test_the_selector_of_a_generate_case_is_recorded(tmp_path: Path) -> None:
    text = """module gk #(parameter int N = 2)(output logic y);
  case (N)
    2: begin : two
      assign y = 1'b1;
    end
    default: begin : other
      assign y = 1'b0;
    end
  endcase
endmodule
module top(output logic y);
  gk u (.y(y));
endmodule
"""

    (entries,) = _entries(tmp_path, text, "gk")

    assert entries[":N"][2] == 2


def test_a_package_constant_and_a_called_function_have_the_entry_the_compiler_gives(tmp_path: Path) -> None:
    text = """package pk;
  localparam int K = 2;
endpackage
module gp #(parameter int N = 2)(output logic y);
  if (pk::K < N && $clog2(N) == 1) begin : gen
    assign y = 1'b1;
  end
endmodule
module top(output logic y);
  gp u (.y(y));
endmodule
"""

    (entries,) = _entries(tmp_path, text, "gp")

    assert ":N" in entries  # the bare name
    assert entries[":pk::K"] == ExpressionEntry(32, True, 2, False)
    assert entries[":$clog2(N)"] == ExpressionEntry(32, True, 1, False)
    assert not any(name.endswith(":$clog2") for name in entries)  # the name of the called function is no operand


def test_a_hex_literal_and_a_literal_with_an_unknown_digit_in_a_generate_condition(tmp_path: Path) -> None:
    text = IF_GENERATE.replace("P == 8'd3", "P == 8'hF3 || P == 4'b1x0")

    (entries,) = _entries(tmp_path, text, "gc")

    assert entries[":8'hF3"] == ExpressionEntry(8, False, 243, False)
    assert entries[":4'b1x0"] == ExpressionEntry(4, False, None, False, Reason.UNFOLDABLE)  # it has a size and no value


def test_an_unsized_decimal_literal_in_a_generate_condition_is_a_signed_32_bit_integer(tmp_path: Path) -> None:
    text = IF_GENERATE.replace("P == 8'd3", "P < 3")

    (entries,) = _entries(tmp_path, text, "gc")

    assert entries[":3"] == ExpressionEntry(32, True, 3, False)


DEFAULTED = """module df #(parameter int D = 8, parameter bit K = (D > 4))(output logic y);
  assign y = K;
endmodule
module top(output logic y);
  df #(.D(6), .K(1'b1)) u (.y(y));
endmodule
"""


def test_the_default_of_an_overridden_parameter_is_recorded_from_its_syntax(tmp_path: Path) -> None:
    (entries,) = _entries(tmp_path, DEFAULTED, "df")

    assert entries[":D"][2] == 6  # the value this instance gave D, in the default `D > 4` that the instance did not use
    assert entries[":4"] == ExpressionEntry(32, True, 4, False)


def test_the_default_of_a_parameter_that_is_not_overridden_is_recorded_as_before(tmp_path: Path) -> None:
    text = DEFAULTED.replace("df #(.D(6), .K(1'b1)) u", "df u")

    (entries,) = _entries(tmp_path, text, "df")

    assert entries[":D"][2] == 8
    assert entries[":4"] == ExpressionEntry(32, True, 4, False)


def test_the_names_and_literals_of_an_overridden_default_equal_those_the_default_gives(tmp_path: Path) -> None:
    """The operands of a default do not depend on whether the instance wrote the parameter: slang binds the default only when
    the instance leaves the parameter out, so the recorder builds the bare names and literals from the syntax and asks the compiler
    for a larger operand (`D > 4`) in both cases."""
    (tmp_path / "given").mkdir()
    (tmp_path / "taken").mkdir()
    (given,) = _entries(tmp_path / "given", DEFAULTED.replace(".D(6)", ".D(8)"), "df")
    (taken,) = _entries(tmp_path / "taken", DEFAULTED.replace("df #(.D(6), .K(1'b1)) u", "df u"), "df")

    assert {name: entry for name, entry in given.items() if name in (":D", ":4")} == {name: entry for name, entry in taken.items() if name in (":D", ":4")}
    assert ":D > 4" in taken and ":D > 4" in given
