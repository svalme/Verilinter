"""CALL_ARGUMENT_ARITHMETIC_TRUNCATION through a whole lint run."""
from collections.abc import Callable

from ....support.lint_harness import LintCaseResult

CODE = "CALL_ARGUMENT_ARITHMETIC_TRUNCATION"
WIDTH = "CALL_ARGUMENT_WIDTH_MISMATCH"

MODULE = """
module top;
  function automatic logic [{width}-1:0] f(input logic [{width}-1:0] a); return a; endfunction
  logic [3:0] p, q; logic [{width}-1:0] r;
  initial r = f({argument});
endmodule
"""


def _lint(lint_inline_case: Callable[[dict[str, str]], LintCaseResult], width: int, argument: str) -> LintCaseResult:
    return lint_inline_case({"top.sv": MODULE.format(width=width, argument=argument)})


class TestCallArgumentArithmeticTruncationRule:
    def test_flags_a_product_wider_than_the_formal(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        # The 4 x 4 bit product has 8 bits of capacity; the width rule sees no difference, because the argument is sized at the formal.
        result = _lint(lint_inline_case, 4, "p * q")

        result.expect_code_once(CODE)
        result.expect_no_code(WIDTH)

    def test_does_not_flag_a_product_that_fits(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        _lint(lint_inline_case, 8, "p * q").expect_no_code(CODE)

    def test_a_size_cast_is_a_boundary(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        _lint(lint_inline_case, 4, "4'(p * q)").expect_no_code(CODE)

    def test_a_sum_of_operands_that_fit_is_not_judged(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        _lint(lint_inline_case, 4, "p + q").expect_no_code(CODE)

    def test_an_output_argument_is_not_judged(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module top;
                  task automatic t(output logic [3:0] o); o = 4'd1; endtask
                  logic [3:0] n;
                  initial t(n);
                endmodule
                """
            }
        )

        result.expect_no_code(CODE)

    def test_judges_each_instance(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child #(parameter int W = 8)(input logic [3:0] p, q, output logic [W-1:0] o);
                  function automatic logic [W-1:0] f(input logic [W-1:0] a); return a; endfunction
                  assign o = f(p * q);
                endmodule
                module top;
                  logic [3:0] p, q; logic [7:0] o8; logic [3:0] o4;
                  child #(.W(8)) u1(.p, .q, .o(o8));
                  child #(.W(4)) u2(.p, .q, .o(o4));
                endmodule
                """
            }
        )

        result.expect_code_once(CODE)
