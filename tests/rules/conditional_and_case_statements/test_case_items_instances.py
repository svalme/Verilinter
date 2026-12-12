"""NO_DUPLICATE_CASE_ITEM and CASE_OVERLAPPING_ITEMS judge the items in each instance: a label that names a constant has its value."""
from src.pkg.handlers.register_handlers import *
from tests.support.assignment_width_helpers import _diagnostics

DUPLICATE = "NO_DUPLICATE_CASE_ITEM"
OVERLAP = "CASE_OVERLAPPING_ITEMS"


def _case(items: str, header: str = "") -> str:
    return (
        f"module m {header}(input logic [3:0] s, output logic y);\n  localparam logic [3:0] A = 4'd1;\n  localparam logic [3:0] B = 4'd1;\n"
        f"  always_comb case (s)\n{items}\n    default: y = 1'b0;\n  endcase\nendmodule\n"
    )


def _instances(diagnostic: dict) -> list[tuple[dict, list[str]]]:
    return [(entry["parameters"], entry["instances"]) for entry in diagnostic["instances"]]


def test_two_labels_that_name_the_same_constant_are_a_duplicate() -> None:
    text = _case("    A: y = 1'b1;\n    B: y = 1'b0;")

    assert len(_diagnostics(text, DUPLICATE)) == 1
    assert len(_diagnostics(text, OVERLAP)) == 1


def test_a_label_and_a_literal_of_the_same_value_are_a_duplicate() -> None:
    assert len(_diagnostics(_case("    A: y = 1'b1;\n    4'd1: y = 1'b0;"), DUPLICATE)) == 1


def test_labels_with_different_values_are_not_reported() -> None:
    text = _case("    A: y = 1'b1;\n    4'd2: y = 1'b0;")

    assert _diagnostics(text, DUPLICATE) == []
    assert _diagnostics(text, OVERLAP) == []


def test_an_override_that_makes_two_labels_equal_is_reported_with_its_instance() -> None:
    leaf = (
        "module leaf #(parameter logic [3:0] P = 4'd2)(input logic [3:0] s, output logic y);\n  localparam logic [3:0] A = 4'd1;\n"
        "  always_comb case (s)\n    A: y = 1'b1;\n    P: y = 1'b0;\n    default: y = 1'b0;\n  endcase\nendmodule\n"
        "module top(input logic [3:0] s, output logic y, output logic z);\n"
        "  leaf #(.P(4'd1)) same (.s(s), .y(y));\n  leaf #(.P(4'd3)) other (.s(s), .y(z));\nendmodule\n"
    )

    found = _diagnostics(leaf, DUPLICATE)

    assert len(found) == 1
    assert [users for _, users in _instances(found[0])] == [["top.same"]]


def test_a_default_that_would_repeat_but_every_instance_overrides_is_not_reported() -> None:
    leaf = (
        "module leaf #(parameter logic [3:0] P = 4'd1)(input logic [3:0] s, output logic y);\n  localparam logic [3:0] A = 4'd1;\n"
        "  always_comb case (s)\n    A: y = 1'b1;\n    P: y = 1'b0;\n    default: y = 1'b0;\n  endcase\nendmodule\n"
        "module top(input logic [3:0] s, output logic y);\n  leaf #(.P(4'd3)) u (.s(s), .y(y));\nendmodule\n"
    )

    assert _diagnostics(leaf, DUPLICATE) == []


def test_a_wildcard_covering_another_item_overlaps_without_duplicating() -> None:
    text = (
        "module m(input logic [3:0] s, output logic y);\n  always_comb casez (s)\n    4'b00??: y = 1'b1;\n    4'b0010: y = 1'b0;\n"
        "    default: y = 1'b0;\n  endcase\nendmodule\n"
    )

    assert len(_diagnostics(text, OVERLAP)) == 1
    assert _diagnostics(text, DUPLICATE) == []


def test_ranges_of_a_case_inside_that_meet_overlap() -> None:
    text = (
        "module m(input logic [3:0] s, output logic y);\n  always_comb case (s) inside\n    [4'd0:4'd4]: y = 1'b1;\n    [4'd2:4'd6]: y = 1'b0;\n"
        "    default: y = 1'b0;\n  endcase\nendmodule\n"
    )

    assert len(_diagnostics(text, OVERLAP)) == 1
    assert _diagnostics(text, DUPLICATE) == []


def test_a_value_inside_a_range_overlaps_it() -> None:
    text = (
        "module m(input logic [3:0] s, output logic y);\n  localparam logic [3:0] A = 4'd3;\n  always_comb case (s) inside\n"
        "    [4'd0:4'd4]: y = 1'b1;\n    A: y = 1'b0;\n    default: y = 1'b0;\n  endcase\nendmodule\n"
    )

    assert len(_diagnostics(text, OVERLAP)) == 1


def test_ranges_that_do_not_meet_are_not_reported() -> None:
    text = (
        "module m(input logic [3:0] s, output logic y);\n  always_comb case (s) inside\n    [4'd0:4'd2]: y = 1'b1;\n    [4'd3:4'd6]: y = 1'b0;\n"
        "    default: y = 1'b0;\n  endcase\nendmodule\n"
    )

    assert _diagnostics(text, OVERLAP) == []


def test_conditions_that_read_a_runtime_signal_are_not_compared_even_when_the_flags_fold_them() -> None:
    text = (
        "module m #(parameter bit A = 0, parameter bit B = 0)(input logic r, input logic q, output logic y);\n"
        "  always_comb case (1'b1)\n    A && r: y = 1'b1;\n    B && q: y = 1'b0;\n    default: y = 1'b0;\n  endcase\nendmodule\n"
    )

    assert _diagnostics(text, DUPLICATE) == []
    assert _diagnostics(text, OVERLAP) == []


def test_labels_made_only_of_constants_are_still_compared_when_they_are_computed() -> None:
    text = _case("    A + 4'd1: y = 1'b1;\n    B + 4'd1: y = 1'b0;")

    assert len(_diagnostics(text, DUPLICATE)) == 1
