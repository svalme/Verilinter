"""PORT_CONNECTION_ARITHMETIC_TRUNCATION."""
from collections.abc import Callable

from ....support.lint_harness import LintCaseResult

CODE = "PORT_CONNECTION_ARITHMETIC_TRUNCATION"


class TestPortConnectionArithmeticTruncationRule:
    def test_flags_product_wider_than_the_port(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        # The 4 x 4 bit product has 8 bits of capacity; a 4-bit port loses the upper half.
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a);
                endmodule
                module top;
                  wire [3:0] p, q;
                  child u1(.a(p * q));
                endmodule
                """
            }
        )

        result.expect_code_once(CODE)
        result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_does_not_flag_product_that_fits(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [7:0] a);
                endmodule
                module top;
                  wire [3:0] p, q;
                  child u1(.a(p * q));
                endmodule
                """
            }
        )

        result.expect_no_code(CODE)

    def test_judges_each_instance_and_names_the_failing_one(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child #(parameter int W = 8) (input [W-1:0] a);
                endmodule
                module top;
                  wire [3:0] p, q;
                  child #(.W(8)) u1(.a(p * q));
                  child #(.W(4)) u2(.a(p * q));
                endmodule
                """
            }
        )

        result.expect_code_once(CODE)

    def test_does_not_flag_output_connection(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(output [3:0] a);
                  assign a = 4'd1;
                endmodule
                module top;
                  wire [7:0] w;
                  child u1(.a(w));
                endmodule
                """
            }
        )

        result.expect_no_code(CODE)

    def test_size_cast_is_a_boundary(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a);
                endmodule
                module top;
                  wire [3:0] p, q;
                  child u1(.a(4'(p * q)));
                endmodule
                """
            }
        )

        result.expect_no_code(CODE)
