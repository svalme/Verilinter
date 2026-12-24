"""NO_DUPLICATE_CASE_GENERATE_ITEM judges the items of a generate case in each instance, whether or not the selector picks them."""
from src.pkg.handlers.register_handlers import *
from tests.support.assignment_width_helpers import _diagnostics

CODE = "NO_DUPLICATE_CASE_GENERATE_ITEM"
PROCEDURAL = "NO_DUPLICATE_CASE_ITEM"


def _generate_case(items: str, selector_default: int = 4) -> str:
    return (
        f"module m #(parameter int N = {selector_default}, parameter int M = 4)(input logic a, output logic y);\n"
        f"  case (N)\n{items}\n    default: begin : g_other\n      assign y = 1'b0;\n    end\n  endcase\nendmodule\n"
    )


def _block(label: str, value: str) -> str:
    return f"    {value}: begin : {label}\n      assign y = a;\n    end"


def test_the_same_constant_on_two_items_is_reported_where_the_selector_picks_it() -> None:
    assert len(_diagnostics(_generate_case(_block("g1", "4") + "\n" + _block("g2", "4")), CODE)) == 1


def test_the_same_constant_on_two_items_is_reported_where_the_selector_picks_neither() -> None:
    text = _generate_case(_block("g1", "4") + "\n" + _block("g2", "4"), 7)

    assert len(_diagnostics(text, CODE)) == 1


def test_a_parameter_and_a_literal_with_the_same_value_are_the_same_item() -> None:
    assert len(_diagnostics(_generate_case(_block("g1", "M") + "\n" + _block("g2", "4")), CODE)) == 1


def test_a_computed_item_has_the_value_the_instance_gives_it() -> None:
    assert len(_diagnostics(_generate_case(_block("g1", "M + 1") + "\n" + _block("g2", "5")), CODE)) == 1


def test_the_same_constant_twice_in_one_item_list_is_reported() -> None:
    assert len(_diagnostics(_generate_case("    3, 3: begin : g1\n      assign y = a;\n    end"), CODE)) == 1


def test_distinct_items_are_not_reported() -> None:
    assert _diagnostics(_generate_case(_block("g1", "3") + "\n" + _block("g2", "4")), CODE) == []


def test_a_parameter_and_a_literal_with_different_values_are_not_reported() -> None:
    assert _diagnostics(_generate_case(_block("g1", "M") + "\n" + _block("g2", "5")), CODE) == []


def test_the_procedural_rule_leaves_a_generate_case_to_this_rule() -> None:
    text = _generate_case(_block("g1", "4") + "\n" + _block("g2", "4"))

    assert _diagnostics(text, PROCEDURAL) == []
    assert _diagnostics(text, "CASE_OVERLAPPING_ITEMS") == []


def test_this_rule_leaves_a_case_statement_to_the_procedural_rule() -> None:
    text = (
        "module m(input logic [1:0] s, output logic y);\n  always_comb case (s)\n    2'd1: y = 1'b1;\n    2'd1: y = 1'b0;\n"
        "    default: y = 1'b0;\n  endcase\nendmodule\n"
    )

    assert _diagnostics(text, CODE) == []
    assert len(_diagnostics(text, PROCEDURAL)) == 1


def test_the_finding_names_the_instances_that_have_the_repeat() -> None:
    leaf = (
        "module leaf #(parameter int N = 1)(input logic a, output logic y);\n  localparam int K = 2;\n  case (N)\n"
        "    K: begin : g1\n      assign y = a;\n    end\n    2: begin : g2\n      assign y = ~a;\n    end\n"
        "    default: begin : g3\n      assign y = 1'b0;\n    end\n  endcase\nendmodule\n"
    )
    top = "module top(input logic a, output logic y);\n  leaf #(.N(2)) u(.a(a), .y(y));\nendmodule\n"
    found = _diagnostics(leaf + top, CODE)

    assert len(found) == 1
    assert found[0]["instances"]
