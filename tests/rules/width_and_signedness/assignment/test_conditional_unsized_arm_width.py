import pytest

from tests.support.lint_harness import run_inline_lint_case

_CODES = {"ASSIGNMENT_WIDTH_MISMATCH", "ASSIGNMENT_TRUNCATION"}


def _codes(expr: str, arm_width: int = 8, target_width: int = 4) -> set[str]:
    src = (
        f"module top(input logic c, input logic d, input logic [{arm_width - 1}:0] a, input logic [3:0] n, output logic [{target_width - 1}:0] o);\n"
        f"  assign o = {expr};\nendmodule"
    )
    return {d["code"] for d in run_inline_lint_case({"top.sv": src}).diagnostics} & _CODES


@pytest.mark.parametrize("expr", ["c ? a : 0", "c ? 0 : a", "c ? a : '0", "c ? a : 'd0", "c ? (a) : (0)", "c ? (d ? a : 0) : 0", "c ? 0 : (d ? a : 0)"])
def test_a_wider_arm_is_truncated_whatever_the_literal_arm_is(expr):
    assert _CODES == _codes(expr)


@pytest.mark.parametrize("expr", ["c ? n : 0", "c ? 0 : n", "c ? (d ? n : 0) : 0"])
def test_an_arm_that_fits_is_not_reported(expr):
    assert not _codes(expr)


def test_a_narrower_arm_into_a_wider_target_is_not_a_mismatch():
    assert not _codes("c ? n : 0", target_width=8)


def test_an_arm_with_no_width_keeps_the_conditional_unchecked():
    assert not _codes("c ? undeclared_name : 0")


def test_a_conditional_of_signals_is_left_to_the_assignment_rules():
    src = (
        "module top(input logic c, input logic [7:0] a, output logic [3:0] o);\n"
        "  assign o = c ? a : 0;\nendmodule"
    )
    codes = {d["code"] for d in run_inline_lint_case({"top.sv": src}).diagnostics}
    assert "ARITHMETIC_RESULT_TRUNCATION" not in codes
    assert "ASSIGNMENT_TRUNCATION" in codes
