"""A legal design gives the same findings at any nesting depth.

The walks of the syntax tree and the scope chain have no depth limit. A walk that stopped at a fixed depth
would make the caller read "not found", and the same logic at a greater depth would gain findings it does not
have at a shallow one."""
from __future__ import annotations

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


def test_findings_of_nested_generate_blocks_match_a_shallow_design_at_any_depth() -> None:
    expected = _counts(10)
    for levels in (63, 70, 130, 300, 900):
        assert _counts(levels) == expected, levels


def _nested_begin_end(levels: int) -> str:
    opens = "".join(f"begin : b{i}\n" for i in range(levels))
    return f"module m(input logic a, output logic y);\nalways_comb begin\n{opens}y = a;\n" + "end\n" * levels + "end\nendmodule\n"


def _block_counts(levels: int) -> dict[str, int]:
    with terminates_within(budget_s=30):
        result = run_inline_lint_case({"m.sv": _nested_begin_end(levels)}, allow_parse_errors=False)
    return {code: len(result.for_code(code)) for code in DEPTH_SENSITIVE_CODES}


def test_findings_of_nested_procedural_blocks_match_a_shallow_design_at_any_depth() -> None:
    expected = _block_counts(10)
    for levels in (63, 130, 300, 900):
        assert _block_counts(levels) == expected, levels
