"""DIVISION_BY_ZERO_CONSTANT judges a divisor in each instance, so a named constant and an override are seen."""
from src.pkg.handlers.register_handlers import *
from tests.support.assignment_width_helpers import _diagnostics

CODE = "DIVISION_BY_ZERO_CONSTANT"

LEAF = """module leaf #(parameter int D = 4)(input logic [7:0] a, output logic [7:0] o);
  assign o = a / D;
endmodule
"""


def _instances(diagnostic: dict) -> list[tuple[dict, list[str]]]:
    return [(entry["parameters"], entry["instances"]) for entry in diagnostic["instances"]]


def test_a_localparam_with_the_value_zero_is_a_zero_divisor() -> None:
    text = "module m(input logic [7:0] a, output logic [7:0] o);\n  localparam int Z = 0;\n  assign o = a / Z;\nendmodule\n"

    assert len(_diagnostics(text, CODE)) == 1


def test_an_override_to_zero_is_reported_with_its_instance() -> None:
    found = _diagnostics(
        LEAF + "module top(input logic [7:0] a, output logic [7:0] o, output logic [7:0] p);\n"
        "  leaf #(.D(0)) bad (.a(a), .o(o));\n  leaf #(.D(2)) good (.a(a), .o(p));\nendmodule\n",
        CODE,
    )

    assert len(found) == 1
    assert _instances(found[0]) == [({"D": "0"}, ["top.bad"])]


def test_a_default_of_zero_that_every_instance_overrides_is_not_reported() -> None:
    text = LEAF.replace("D = 4", "D = 0") + "module top(input logic [7:0] a, output logic [7:0] o);\n  leaf #(.D(2)) u (.a(a), .o(o));\nendmodule\n"

    assert _diagnostics(text, CODE) == []


def test_a_divisor_computed_from_a_parameter_is_judged_per_instance() -> None:
    text = (
        "module leaf #(parameter int D = 4)(input logic [7:0] a, output logic [7:0] o);\n  assign o = a % (D - 4);\nendmodule\n"
        "module top(input logic [7:0] a, output logic [7:0] o, output logic [7:0] p);\n"
        "  leaf #(.D(4)) bad (.a(a), .o(o));\n  leaf #(.D(6)) good (.a(a), .o(p));\nendmodule\n"
    )

    found = _diagnostics(text, CODE)

    assert len(found) == 1
    assert _instances(found[0]) == [({"D": "4"}, ["top.bad"])]


def test_a_runtime_divisor_is_not_judged() -> None:
    text = "module m(input logic [7:0] a, input logic [7:0] n, output logic [7:0] o);\n  assign o = a / n;\nendmodule\n"

    assert _diagnostics(text, CODE) == []
