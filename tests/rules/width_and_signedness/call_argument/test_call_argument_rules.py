"""CALL_ARGUMENT_WIDTH_MISMATCH, CALL_ARGUMENT_TRUNCATION and CALL_ARGUMENT_SIGNEDNESS_MISMATCH through a whole lint run."""
from collections.abc import Callable

from ....support.lint_harness import LintCaseResult

WIDTH = "CALL_ARGUMENT_WIDTH_MISMATCH"
TRUNCATION = "CALL_ARGUMENT_TRUNCATION"
SIGNEDNESS = "CALL_ARGUMENT_SIGNEDNESS_MISMATCH"

CHILD = """
module child #(parameter int W = 4)(input logic [3:0] x, output logic [3:0] y);
  function automatic logic [3:0] f(input logic [W-1:0] a); return a[3:0]; endfunction
  assign y = f(x);
endmodule
"""


class TestCallArgumentRules:
    def test_a_wider_input_is_a_width_mismatch_and_a_truncation(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module top;
                  function automatic logic [3:0] f4(input logic [3:0] a); return a; endfunction
                  logic [7:0] w8; logic [3:0] r4;
                  initial r4 = f4(w8);
                endmodule
                """
            }
        )
        result.expect_code_once(WIDTH)
        result.expect_code_once(TRUNCATION)
        result.expect_no_code(SIGNEDNESS)

    def test_a_narrower_input_is_a_width_mismatch_only(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module top;
                  function automatic logic [7:0] f8(input logic [7:0] a); return a; endfunction
                  logic [3:0] w4; logic [7:0] r8;
                  initial r8 = f8(w4);
                endmodule
                """
            }
        )
        result.expect_code_once(WIDTH)
        result.expect_no_code(TRUNCATION)

    def test_a_signed_input_to_an_unsigned_formal_is_a_signedness_mismatch_only(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module top;
                  function automatic logic [3:0] fu(input logic [3:0] a); return a; endfunction
                  logic signed [3:0] s4; logic [3:0] r4;
                  initial r4 = fu(s4);
                endmodule
                """
            }
        )
        result.expect_code_once(SIGNEDNESS)
        result.expect_no_code(WIDTH)
        result.expect_no_code(TRUNCATION)

    def test_the_finding_sits_at_the_argument(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": "module top;\n  function automatic logic [3:0] f4(input logic [3:0] a); return a; endfunction\n  logic [7:0] w8; logic [3:0] r4;\n  initial r4 = f4(w8);\nendmodule\n"
            }
        )
        finding = result.expect_code_once(WIDTH)
        assert (finding["line"], finding["col"]) == (4, 19)  # the `w8` of `f4(w8)`

    def test_a_call_of_a_system_function_is_not_judged(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {"top.sv": "module top;\n  logic [7:0] w8; logic [3:0] r4;\n  initial r4 = $clog2(w8);\nendmodule\n"}
        )
        for code in (WIDTH, TRUNCATION, SIGNEDNESS):
            result.expect_no_code(code)

    def test_a_ref_argument_is_not_judged(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module top;
                  function automatic logic [3:0] fr(ref logic [3:0] a); return a; endfunction
                  logic [3:0] u4; logic [3:0] r4;
                  initial r4 = fr(u4);
                endmodule
                """
            }
        )
        for code in (WIDTH, TRUNCATION, SIGNEDNESS):
            result.expect_no_code(code)

    def test_only_the_instances_where_the_formal_differs_are_named(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": CHILD
                + """
                module top(input logic [3:0] x, output logic [3:0] ya, yb);
                  child #(.W(4)) u_same(.x(x), .y(ya));
                  child #(.W(2)) u_narrow(.x(x), .y(yb));
                endmodule
                """
            }
        )
        finding = result.expect_code_once(TRUNCATION)
        assert [entry["instances"] for entry in finding["instances"]] == [["top.u_narrow"]]

    def test_a_call_in_a_module_nobody_elaborates_is_not_judged(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module top #(parameter ENABLE = 0);
                  function automatic logic [3:0] f4(input logic [3:0] a); return a; endfunction
                  logic [7:0] w8; logic [3:0] r4;
                  generate if (ENABLE) begin : g
                    always_comb r4 = f4(w8);
                  end endgenerate
                endmodule
                """
            }
        )
        for code in (WIDTH, TRUNCATION, SIGNEDNESS):
            result.expect_no_code(code)
