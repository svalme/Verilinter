import pytest

from tests.support.lint_harness import run_inline_lint_case

from src.pkg.parser.syntax_kinds import READ_WRITE_ASSIGNMENT_KINDS, SHIFT_ASSIGNMENT_KINDS


def _codes(operator: str, source_width: int, target_width: int = 4) -> set[str]:
    src = (
        f"module top(input logic clk, input logic [{source_width - 1}:0] a, output logic [{target_width - 1}:0] o);\n"
        f"  always_ff @(posedge clk) o {operator} a;\nendmodule"
    )
    return {d["code"] for d in run_inline_lint_case({"top.sv": src}).diagnostics}


def test_every_compound_assignment_operator_has_a_syntax_kind():
    assert len(READ_WRITE_ASSIGNMENT_KINDS) == 12
    assert len(SHIFT_ASSIGNMENT_KINDS) == 4


@pytest.mark.parametrize("operator", ["+=", "-=", "*=", "/=", "%=", "&=", "|=", "^="])
def test_a_wider_operand_truncates_through_the_operation(operator):
    assert {"ASSIGNMENT_WIDTH_MISMATCH", "ASSIGNMENT_TRUNCATION"} <= _codes(operator, 8)


@pytest.mark.parametrize("operator", ["+=", "-=", "*=", "/=", "%=", "&=", "|=", "^="])
def test_a_narrower_or_equal_operand_is_not_a_mismatch(operator):
    for width in (2, 4):
        assert not {"ASSIGNMENT_WIDTH_MISMATCH", "ASSIGNMENT_TRUNCATION"} & _codes(operator, width)


@pytest.mark.parametrize("operator", ["<<=", ">>=", "<<<=", ">>>="])
def test_a_shift_amount_is_self_determined(operator):
    assert not {"ASSIGNMENT_WIDTH_MISMATCH", "ASSIGNMENT_TRUNCATION"} & _codes(operator, 8)
