"""A legal expression gives the same findings at any nesting depth.

Several expression queries walk a fixed number of syntax levels and then stop, returning "not found". The same
logic at a greater depth then loses a finding or gains one that a shallow expression does not have."""
from __future__ import annotations

import pytest

from tests.support.lint_harness import run_inline_lint_case
from tests.support.termination import terminates_within


def _nested_parentheses_comparison(levels: int) -> str:
    opened, closed = "(" * levels, ")" * levels
    return f"module m(input logic a, output logic y);\n  assign y = ({opened}a{closed} == {opened}a{closed});\nendmodule\n"


def _nested_calls(levels: int) -> str:
    call = "a"
    for _ in range(levels):
        call = f"inc({call})"
    return (
        "module m(input logic [7:0] a, output logic [7:0] y);\n"
        "  function automatic logic [7:0] inc(logic [7:0] val);\n"
        "    return val + 8'd1;\n"
        "  endfunction\n"
        f"  assign y = {call};\n"
        "endmodule\n"
    )


def _count(text: str, code: str) -> int:
    with terminates_within(budget_s=30):
        result = run_inline_lint_case({"m.sv": text}, allow_parse_errors=False)
    return len(result.for_code(code))


def test_self_comparison_is_found_below_the_parentheses_unwrapping_bound() -> None:
    assert _count(_nested_parentheses_comparison(10), "SELF_COMPARISON") == 1
    assert _count(_nested_parentheses_comparison(64), "SELF_COMPARISON") == 1


@pytest.mark.xfail(
    strict=True,
    reason="unwrapping parentheses stops after 64 levels and leaves the wrapper in place; the comparison of identical operands is missed",
)
def test_self_comparison_is_found_above_the_parentheses_unwrapping_bound() -> None:
    assert _count(_nested_parentheses_comparison(65), "SELF_COMPARISON") == 1


def test_function_argument_binds_to_its_formal_below_the_call_nesting_bound() -> None:
    assert _count(_nested_calls(41), "UNUSED_VARIABLE") == _count(_nested_calls(10), "UNUSED_VARIABLE")


@pytest.mark.xfail(
    strict=True,
    reason="the walk from an argument up to its call stops at a fixed number of syntax levels; a formal that is used is reported as unused",
)
def test_function_argument_binds_to_its_formal_above_the_call_nesting_bound() -> None:
    assert _count(_nested_calls(70), "UNUSED_VARIABLE") == _count(_nested_calls(10), "UNUSED_VARIABLE")
