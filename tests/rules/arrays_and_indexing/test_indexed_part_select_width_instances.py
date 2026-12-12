"""INDEXED_PART_SELECT_WIDTH judges the width of an indexed part select in each instance, not at its parameter defaults."""
from src.pkg.handlers.register_handlers import *
from tests.support.assignment_width_helpers import _diagnostics

CODE = "INDEXED_PART_SELECT_WIDTH"

LEAF = """module leaf #(parameter int W = 4)(input logic [15:0] v, output logic o);
  assign o = |v[0 +: W];
endmodule
"""


def _instances(diagnostic: dict) -> list[tuple[dict, list[str]]]:
    return [(entry["parameters"], entry["instances"]) for entry in diagnostic["instances"]]


def test_an_override_that_makes_the_width_zero_is_reported_with_its_instance() -> None:
    found = _diagnostics(
        LEAF + "module top(input logic [15:0] a, output logic o, output logic p);\n"
        "  leaf #(.W(0)) bad (.v(a), .o(o));\n  leaf #(.W(4)) good (.v(a), .o(p));\nendmodule\n",
        CODE,
    )

    assert len(found) == 1
    assert _instances(found[0]) == [({"W": "0"}, ["top.bad"])]


def test_a_default_that_would_fail_but_every_instance_overrides_is_not_reported() -> None:
    text = "module leaf #(parameter int W = 0)(input logic [15:0] v, output logic o);\n  assign o = |v[0 +: W];\nendmodule\n" + (
        "module top(input logic [15:0] a, output logic o);\n  leaf #(.W(4)) u (.v(a), .o(o));\nendmodule\n"
    )

    assert _diagnostics(text, CODE) == []


def test_a_width_derived_from_a_parameter_is_judged_per_instance() -> None:
    text = (
        "module leaf #(parameter int W = 8)(input logic [15:0] v, output logic o);\n"
        "  localparam int L = W - 4;\n  assign o = |v[7 -: L];\nendmodule\n"
        "module top(input logic [15:0] a, output logic o, output logic p);\n"
        "  leaf #(.W(4)) bad (.v(a), .o(o));\n  leaf #(.W(8)) good (.v(a), .o(p));\nendmodule\n"
    )

    found = _diagnostics(text, CODE)

    assert len(found) == 1
    assert _instances(found[0]) == [({"W": "4"}, ["top.bad"])]


def test_a_width_in_a_branch_no_instance_takes_is_not_reported() -> None:
    text = (
        "module leaf #(parameter bit ON = 0)(input logic [15:0] v, output logic o);\n"
        "  if (ON) begin : g\n    assign o = |v[0 +: 0];\n  end else begin : h\n    assign o = |v[0 +: 2];\n  end\nendmodule\n"
    )

    assert _diagnostics(text, CODE) == []
