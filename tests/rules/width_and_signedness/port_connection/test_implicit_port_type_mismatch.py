"""IMPLICIT_PORT_TYPE_MISMATCH."""
from collections.abc import Callable

import pytest

from ....support.lint_harness import LintCaseResult

CODE = "IMPLICIT_PORT_TYPE_MISMATCH"

# (port declaration, signal declaration, connection): each pair differs in exactly one of width, sign or state
DIFFERENT = {
    "width": ("input [3:0] a", "wire [7:0] a;", ".a"),
    "sign": ("input logic signed [3:0] a", "logic [3:0] a;", ".a"),
    "state": ("input logic [3:0] a", "bit [3:0] a;", ".a"),
    "wildcard_width": ("input [3:0] a", "wire [7:0] a;", ".*"),
    "wildcard_sign": ("input logic signed [3:0] a", "logic [3:0] a;", ".*"),
    "wildcard_state": ("input logic [3:0] a", "bit [3:0] a;", ".*"),
    "inout_width": ("inout [7:0] a", "wire [3:0] a;", ".a"),
}


def _case(port: str, signal: str, connection: str) -> dict[str, str]:
    return {
        "top.sv": f"""
        module child({port});
        endmodule
        module top;
          {signal}
          child u1({connection});
        endmodule
        """
    }


class TestImplicitPortTypeMismatchRule:
    @pytest.mark.parametrize("name", sorted(DIFFERENT))
    def test_flags_a_type_that_is_not_equivalent(self, name: str, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(_case(*DIFFERENT[name]))

        result.expect_code_once(CODE)
        # the explicit-connection rules do not judge a `.name` or `.*` connection
        result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")
        result.expect_no_code("PORT_CONNECTION_SIGNEDNESS_MISMATCH")

    def test_does_not_flag_equivalent_types(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(_case("input logic signed [3:0] a", "logic signed [3:0] a;", ".a"))

        result.expect_no_code(CODE)

    def test_a_net_port_takes_a_variable_of_the_same_state(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(_case("input wire [3:0] a", "logic [3:0] a;", ".*"))

        result.expect_no_code(CODE)

    def test_does_not_flag_an_explicit_connection(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(_case("input [3:0] a", "wire [7:0] a;", ".a(a)"))

        result.expect_no_code(CODE)
        result.expect_code_once("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_wildcard_reports_at_the_failing_instance_only(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child #(parameter int W = 4) (input [W-1:0] a);
                endmodule
                module top;
                  wire [3:0] a;
                  child #(.W(4)) u1(.*);
                  child #(.W(8)) u2(.*);
                endmodule
                """
            }
        )

        findings = result.expect_code_count(CODE, 1)
        # only the instance with the override fails; the finding names the module instance that holds it
        assert findings[0]["line"] == 6
        assert [entry["instances"] for entry in findings[0]["instances"]] == [["top"]]

    def test_a_port_that_takes_its_default_joins_nothing(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a = 4'd1);
                endmodule
                module top;
                  child u1(.*);
                endmodule
                """
            }
        )

        result.expect_no_code(CODE)

    def test_an_instance_array_is_not_judged(self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a);
                endmodule
                module top;
                  wire [7:0] a;
                  child u1 [1:0] (.a);
                endmodule
                """
            }
        )

        result.expect_no_code(CODE)
