"""CONSTANT_INDEX_OUT_OF_RANGE judges a select against the vector it has in each instance, not at its parameter defaults."""
from src.pkg.handlers.register_handlers import *
from tests.support.assignment_width_helpers import _diagnostics

CODE = "CONSTANT_INDEX_OUT_OF_RANGE"

LEAF = """module leaf #(parameter int N = 8)(input logic [N-1:0] v, output logic o);
  assign o = v[6];
endmodule
"""


def _instances(diagnostic: dict) -> list[tuple[dict, list[str]]]:
    return [(entry["parameters"], entry["instances"]) for entry in diagnostic["instances"]]


def test_the_finding_names_the_instance_that_gives_the_narrow_width() -> None:
    found = _diagnostics(
        LEAF + "module top(input logic [3:0] a, input logic [7:0] b, output logic o, output logic p);\n"
        "  leaf #(.N(4)) narrow (.v(a), .o(o));\n  leaf #(.N(8)) wide (.v(b), .o(p));\nendmodule\n",
        CODE,
    )

    assert len(found) == 1
    assert _instances(found[0]) == [({"N": "4"}, ["top.narrow"])]


def test_a_module_no_file_instantiates_is_judged_at_its_defaults() -> None:
    narrow = "module leaf #(parameter int N = 4)(input logic [N-1:0] v, output logic o);\n  assign o = v[6];\nendmodule\n"

    assert len(_diagnostics(narrow, CODE)) == 1
    assert _diagnostics(LEAF, CODE) == []


def test_a_range_that_does_not_start_at_zero_is_judged_with_its_bounds_in_the_instance() -> None:
    text = (
        "module leaf #(parameter int B = 5)(input logic [B+3:B] v, output logic o, output logic p);\n"
        "  assign o = v[8];\n  assign p = v[4];\nendmodule\n"
        "module top(input logic [8:5] a, output logic o, output logic p);\n  leaf #(.B(5)) u (.v(a), .o(o), .p(p));\nendmodule\n"
    )

    found = _diagnostics(text, CODE)

    assert [(item["line"]) for item in found] == [3]  # v[4] is below the lowest index of [8:5]; v[8] is its highest


def test_an_index_that_is_not_a_constant_in_the_instance_is_not_judged() -> None:
    text = (
        "module leaf #(parameter int N = 4)(input logic [N-1:0] v, input logic [2:0] k, output logic o);\n"
        "  assign o = v[k];\nendmodule\n"
    )

    assert _diagnostics(text, CODE) == []


def test_a_select_of_a_parameter_is_not_judged() -> None:
    text = "module leaf #(parameter logic [3:0] P = 4'd5)(output logic o);\n  assign o = P[6];\nendmodule\n"

    assert _diagnostics(text, CODE) == []


def _guarded(statement: str, last: int) -> list[dict]:
    text = (
        "module leaf #(parameter bit LAST = 1, parameter int W = 34)(input logic [W-1:0] m, input logic c, output logic a);\n"
        "  localparam int OFF = W;\n  always_comb begin\n    " + statement + "\n  end\nendmodule\n"
        "module top(input logic [33:0] m, input logic c, output logic a);\n"
        f"  leaf #(.LAST({last}), .W(34)) u (.m(m), .c(c), .a(a));\nendmodule\n"
    )
    return _diagnostics(text, CODE)


def test_a_select_in_the_arm_a_constant_condition_does_not_take_is_not_judged() -> None:
    assert _guarded("a = LAST ? m[OFF] : 1'b1;", 0) == []
    assert _guarded("if (LAST) a = m[OFF]; else a = 1'b0;", 0) == []
    assert _guarded("if (!LAST) a = 1'b0; else a = m[OFF];", 0) == []
    assert _guarded("a = LAST ? 1'b1 : m[OFF];", 1) == []


def test_a_select_in_the_arm_the_instance_takes_is_judged() -> None:
    assert len(_guarded("a = LAST ? m[OFF] : 1'b1;", 1)) == 1
    assert len(_guarded("if (LAST) a = m[OFF]; else a = 1'b0;", 1)) == 1
    assert len(_guarded("if (LAST) a = 1'b0; else a = m[OFF];", 0)) == 1
    assert len(_guarded("if (!LAST) a = 1'b0; else a = m[OFF];", 1)) == 1


def test_a_select_under_a_condition_that_is_not_a_constant_is_judged() -> None:
    assert len(_guarded("a = c ? m[OFF] : 1'b1;", 0)) == 1
    assert len(_guarded("if (c) a = m[OFF]; else a = 1'b0;", 0)) == 1


def test_a_condition_made_of_constants_is_read_as_the_value_it_has_in_the_instance() -> None:
    assert _guarded("a = (W > 40) ? m[OFF] : 1'b1;", 1) == []
    assert len(_guarded("a = (W > 30) ? m[OFF] : 1'b1;", 1)) == 1


def test_the_right_operand_of_a_short_circuit_is_not_judged_when_the_left_one_keeps_it_from_being_evaluated() -> None:
    assert _guarded("a = LAST && m[OFF];", 0) == []
    assert _guarded("a = !LAST || m[OFF];", 0) == []
    assert _guarded("a = (LAST && c) && m[OFF];", 0) == []


def test_the_right_operand_of_a_short_circuit_is_judged_when_the_instance_evaluates_it() -> None:
    assert len(_guarded("a = LAST && m[OFF];", 1)) == 1
    assert len(_guarded("a = !LAST || m[OFF];", 1)) == 1
    assert len(_guarded("a = c && m[OFF];", 0)) == 1


def test_the_left_operand_of_a_short_circuit_is_always_evaluated() -> None:
    assert len(_guarded("a = m[OFF] && LAST;", 0)) == 1
    assert len(_guarded("a = m[OFF] || !LAST;", 1)) == 1


def _fixed(statement: str, declaration: str = "logic [7:0] v") -> list[dict]:
    text = (
        f"module leaf #(parameter bit EN = 0, parameter int N = 4)(input {declaration}, output logic a);\n"
        "  always_comb begin\n    " + statement + "\n  end\nendmodule\n"
        "module top(input logic [7:0] v, output logic a);\n  leaf #(.EN(0), .N(4)) u (.v(v), .a(a));\nendmodule\n"
    )
    return _diagnostics(text, CODE)


def test_a_literal_index_past_a_literal_range_is_judged_under_a_guard_that_is_off() -> None:
    assert len(_fixed("a = EN ? v[99] : 1'b1;")) == 1
    assert len(_fixed("if (EN) a = v[99]; else a = 1'b0;")) == 1
    assert len(_fixed("a = EN && v[99];")) == 1
    assert len(_fixed("a = (EN == 1) && v[99];")) == 1


def test_an_index_or_range_that_names_a_parameter_is_not_judged_under_a_guard_that_is_off() -> None:
    assert _fixed("a = EN ? v[N + 95] : 1'b1;") == []
    assert _fixed("a = EN ? v[99] : 1'b1;", "logic [N+3:0] v") == []
    assert _fixed("a = EN ? v[99] : 1'b1;", "data_t v") == []


def test_a_select_in_a_case_item_the_instance_does_not_select_is_judged() -> None:
    text = (
        "module leaf #(parameter int SEL = 0, parameter int W = 8)(input logic [W-1:0] v, output logic a);\n"
        "  always_comb begin\n    a = 1'b0;\n    case (SEL)\n      1: a = v[W];\n      default: a = 1'b0;\n    endcase\n  end\nendmodule\n"
        "module top(input logic [7:0] v, output logic a);\n  leaf #(.SEL(0), .W(8)) u (.v(v), .a(a));\nendmodule\n"
    )

    assert len(_diagnostics(text, CODE)) == 1


ARRAY_LEAF = """module leaf #(parameter int N = 8)(input logic [7:0] m [N], output logic [7:0] o);
  assign o = m[6];
endmodule
"""


def test_an_element_index_names_the_instance_that_gives_the_small_array() -> None:
    found = _diagnostics(
        ARRAY_LEAF + "module top(input logic [7:0] a [4], input logic [7:0] b [8], output logic [7:0] o, output logic [7:0] p);\n"
        "  leaf #(.N(4)) few (.m(a), .o(o));\n  leaf #(.N(8)) many (.m(b), .o(p));\nendmodule\n",
        CODE,
    )

    assert len(found) == 1
    assert _instances(found[0]) == [({"N": "4"}, ["top.few"])]


def test_an_element_index_of_a_module_no_file_instantiates_is_judged_at_its_defaults() -> None:
    small = ARRAY_LEAF.replace("N = 8", "N = 4")

    assert len(_diagnostics(small, CODE)) == 1
    assert _diagnostics(ARRAY_LEAF, CODE) == []


def test_an_element_index_of_a_range_the_text_does_not_give_a_lowest_index_for_is_not_judged() -> None:
    text = (
        "module leaf #(parameter int L = 1)(input logic [7:0] m [L:4], output logic [7:0] o);\n  assign o = m[9];\nendmodule\n"
        "module top(input logic [7:0] a [1:4], output logic [7:0] o);\n  leaf #(.L(1)) u (.m(a), .o(o));\nendmodule\n"
    )

    assert _diagnostics(text, CODE) == []
