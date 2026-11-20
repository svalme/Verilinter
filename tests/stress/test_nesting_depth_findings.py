"""A legal design gives the same findings at any nesting depth.

The scope walks stop at a fixed depth. When one stops, the caller reads "not found", so the same logic at
a greater depth gains findings it does not have at a shallow one."""
from __future__ import annotations

import pytest

from tests.support.lint_harness import run_inline_lint_case
from tests.support.termination import terminates_within

DEPTH_SENSITIVE_CODES = ("UNUSED_VARIABLE", "NO_IMPLICIT_NET")


def _nested_generate(levels: int) -> str:
    opens = "".join(f"if (1) begin : g{i}\n" for i in range(levels))
    return f"module m(input logic a, output logic y);\n{opens}assign y = a;\n" + "end\n" * levels + "endmodule\n"


def _counts(levels: int) -> dict[str, int]:
    with terminates_within(budget_s=30):
        result = run_inline_lint_case({"m.sv": _nested_generate(levels)}, allow_parse_errors=False)
    return {code: len(result.for_code(code)) for code in DEPTH_SENSITIVE_CODES}


def test_findings_below_the_scope_walk_bound_match_a_shallow_design() -> None:
    assert _counts(63) == _counts(10)


@pytest.mark.xfail(
    strict=True,
    reason="the scope walks stop at a depth of 64 and return 'not found'; findings appear that a shallow design lacks",
)
def test_findings_above_the_scope_walk_bound_match_a_shallow_design() -> None:
    assert _counts(70) == _counts(10)


def _nested_begin_end(levels: int) -> str:
    opens = "".join(f"begin : b{i}\n" for i in range(levels))
    return f"module m(input logic a, output logic y);\nalways_comb begin\n{opens}y = a;\n" + "end\n" * levels + "end\nendmodule\n"


def _block_counts(levels: int) -> dict[str, int]:
    with terminates_within(budget_s=30):
        result = run_inline_lint_case({"m.sv": _nested_begin_end(levels)}, allow_parse_errors=False)
    return {code: len(result.for_code(code)) for code in DEPTH_SENSITIVE_CODES}


def test_findings_of_nested_procedural_blocks_below_the_scope_walk_bound_match_a_shallow_design() -> None:
    assert _block_counts(63) == _block_counts(10)


@pytest.mark.xfail(
    strict=True,
    reason="the scope walks stop at a fixed depth and return 'not found'; findings appear that a shallow design lacks",
)
def test_findings_of_nested_procedural_blocks_above_the_scope_walk_bound_match_a_shallow_design() -> None:
    assert _block_counts(300) == _block_counts(10)
