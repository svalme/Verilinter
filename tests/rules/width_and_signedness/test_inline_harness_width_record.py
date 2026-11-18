"""A snippet run through the inline harness reads slang's widths as a file run does."""
from __future__ import annotations

from tests.support.lint_harness import run_inline_lint_case


def _codes(result) -> list[str]:
    return [d["code"] for d in result.diagnostics]


def test_a_snippet_is_sized_by_slang_where_the_estimator_has_no_width() -> None:
    result = run_inline_lint_case(
        {
            "top.sv": """
module top(input logic [7:0] a, output logic o);
  typedef enum logic [3:0] {E0, E1} e_t;
  assign o = a == E1;
endmodule
"""
        }
    )

    assert "COMPARISON_WIDTH_MISMATCH" in _codes(result)


def test_a_package_in_another_snippet_is_compiled_with_the_file() -> None:
    result = run_inline_lint_case(
        {
            "pk.sv": """
package pk;
  localparam logic [11:0] WIDE = 12'd5;
endpackage
""",
            "top.sv": """
module top(input logic [7:0] a, output logic o);
  assign o = a == pk::WIDE;
endmodule
""",
        }
    )

    assert "COMPARISON_WIDTH_MISMATCH" in _codes(result)


def test_a_snippet_slang_cannot_compile_is_still_linted() -> None:
    result = run_inline_lint_case(
        {"top.sv": "module top(input logic [7:0] a, output logic o);\n  assign o = a == undeclared_name;\nendmodule\n"}
    )

    assert "COMPARISON_WIDTH_MISMATCH" not in _codes(result)
