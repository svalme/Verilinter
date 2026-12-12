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
