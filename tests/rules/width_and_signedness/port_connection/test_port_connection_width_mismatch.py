"""PORT_CONNECTION_WIDTH_MISMATCH and PORT_CONNECTION_SIGNEDNESS_MISMATCH."""
from collections.abc import Callable
from ....support.lint_harness import LintCaseResult


class TestPortConnectionWidthMismatchRule:
    def test_flags_ordered_connection_narrower_than_port(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a);
                endmodule
                module top;
                  wire [7:0] x;
                  child u1(x);
                endmodule
                """
            }
        )

        result.expect_code_once("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_does_not_flag_exact_width_match(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a);
                endmodule
                module top;
                  wire [3:0] x;
                  child u1(.a(x));
                endmodule
                """
            }
        )

        result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_flags_named_connection_narrower_than_port(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a, input [3:0] b);
                endmodule
                module top;
                  wire [3:0] x;
                  wire [7:0] y;
                  child u1(.a(x), .b(y));
                endmodule
                """
            }
        )

        result.expect_code_once("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_flags_bit_select_connection_narrower_than_port(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a);
                endmodule
                module top;
                  wire [7:0] x;
                  child u1(.a(x[2]));
                endmodule
                """
            }
        )

        result.expect_code_once("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_does_not_flag_bit_select_connection_matching_single_bit_port(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        # Boundary: a bit-select is always exactly 1 bit wide.
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input a);
                endmodule
                module top;
                  wire [7:0] x;
                  child u1(.a(x[2]));
                endmodule
                """
            }
        )

        result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_flags_part_select_connection_narrower_than_port(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [7:0] a);
                endmodule
                module top;
                  wire [7:0] x;
                  child u1(.a(x[3:0]));
                endmodule
                """
            }
        )

        result.expect_code_once("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_does_not_flag_part_select_connection_matching_width(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        # Boundary: the part-select's width exactly equals the port's.
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a);
                endmodule
                module top;
                  wire [7:0] x;
                  child u1(.a(x[3:0]));
                endmodule
                """
            }
        )

        result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_flags_sized_literal_connection_mismatched_width(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a);
                endmodule
                module top;
                  child u1(.a(8'hFF));
                endmodule
                """
            }
        )

        result.expect_code_once("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_does_not_flag_sized_literal_connection_matching_width(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a);
                endmodule
                module top;
                  child u1(.a(4'hF));
                endmodule
                """
            }
        )

        result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_flags_mismatch_on_an_output_port_connection(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        # Direction plays no role in `width_mismatch_details` -- confirms the
        # rule checks every bound port, not only inputs.
        result = lint_inline_case(
            {
                "top.sv": """
                module child(output [7:0] y);
                endmodule
                module top;
                  wire [3:0] x;
                  child u1(.y(x));
                endmodule
                """
            }
        )

        result.expect_code_once("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_does_not_flag_concatenation_connection_matching_width(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [7:0] a);
                endmodule
                module top;
                  wire [3:0] p, q;
                  child u1(.a({p, q}));
                endmodule
                """
            }
        )

        result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_does_not_flag_an_unconnected_ordered_port(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        # `bound_port_pairs` yields `conn is None` for a trailing ordered port
        # with no connection at all; `width_mismatch_details` skips it outright.
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a, input [3:0] b);
                endmodule
                module top;
                  wire [3:0] x;
                  child u1(x);
                endmodule
                """
            }
        )

        result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_named_parameter_override_matches_instance_width(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child #(parameter WIDTH = 64) (input [WIDTH-1:0] in);
                endmodule
                module top;
                  wire [3:0] sig4;
                  child #(.WIDTH(4)) u1(.in(sig4));
                endmodule
                """
            }
        )
        result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_named_parameter_override_flags_width_mismatch(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child #(parameter WIDTH = 64) (input [WIDTH-1:0] in);
                endmodule
                module top;
                  wire [7:0] sig8;
                  child #(.WIDTH(4)) u1(.in(sig8));
                endmodule
                """
            }
        )
        result.expect_code_once("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_ordered_parameter_override_matches_instance_width(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child #(parameter WIDTH = 64) (input [WIDTH-1:0] in);
                endmodule
                module top;
                  wire [3:0] sig4;
                  child #(4) u1(.in(sig4));
                endmodule
                """
            }
        )
        result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_ordered_parameter_override_flags_width_mismatch(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child #(parameter WIDTH = 64) (input [WIDTH-1:0] in);
                endmodule
                module top;
                  wire [7:0] sig8;
                  child #(4) u1(.in(sig8));
                endmodule
                """
            }
        )
        result.expect_code_once("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_dependent_parameter_recalculation(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child #(parameter WIDTH = 8, localparam TOTAL = WIDTH + 4) (input [TOTAL-1:0] in);
                endmodule
                module top;
                  wire [19:0] sig20;
                  wire [11:0] sig12;
                  child #(.WIDTH(16)) u1(.in(sig20));
                  child #(.WIDTH(16)) u2(.in(sig12));
                endmodule
                """
            }
        )
        # u1 matches 16 + 4 = 20 bits; u2 has 12 bits connected to 20-bit port (mismatch)
        result.expect_code_once("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_parent_parameter_passed_to_override(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child #(parameter WIDTH = 8) (input [WIDTH-1:0] in);
                endmodule
                module top #(parameter TOP_W = 16) ();
                  wire [15:0] bus16;
                  child #(.WIDTH(TOP_W)) u1(.in(bus16));
                endmodule
                """
            }
        )
        result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")

    def test_cross_file_parameter_override_propagation(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "child.sv": """
                module child #(parameter WIDTH = 64) (input [WIDTH-1:0] in);
                endmodule
                """,
                "top.sv": """
                module top;
                  wire [3:0] sig4;
                  wire [7:0] sig8;
                  child #(.WIDTH(4)) u1(.in(sig4));
                  child #(.WIDTH(4)) u2(.in(sig8));
                endmodule
                """,
            }
        )
        result.expect_code_once("PORT_CONNECTION_WIDTH_MISMATCH")


class TestPortConnectionSignednessMismatchRule:
    def test_flags_signed_port_connected_to_unsigned_identifier(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input signed [3:0] a);
                endmodule
                module top;
                  wire [3:0] x;
                  child u1(.a(x));
                endmodule
                """
            }
        )

        result.expect_code_once("PORT_CONNECTION_SIGNEDNESS_MISMATCH")

    def test_flags_unsigned_port_connected_to_signed_literal(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        # Reverse direction of test_flags_signed_port_connected_to_unsigned_identifier, via a signed literal (`'s`)
        # with a negative value: a signed literal with a non-negative value reads the same in an unsigned port.
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input [3:0] a);
                endmodule
                module top;
                  child u1(.a(4'sb1101));
                endmodule
                """
            }
        )

        result.expect_code_once("PORT_CONNECTION_SIGNEDNESS_MISMATCH")

    def test_does_not_flag_matching_signedness(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input signed [3:0] a);
                endmodule
                module top;
                  wire signed [3:0] x;
                  child u1(.a(x));
                endmodule
                """
            }
        )

        result.expect_no_code("PORT_CONNECTION_SIGNEDNESS_MISMATCH")

    def test_flags_bit_select_connection_to_a_signed_port(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        # A select of a vector is unsigned, so it joins a signed port with a different signedness.
        result = lint_inline_case(
            {
                "top.sv": """
                module child(input signed a);
                endmodule
                module top;
                  wire [7:0] x;
                  child u1(.a(x[2]));
                endmodule
                """
            }
        )

        result.expect_code_once("PORT_CONNECTION_SIGNEDNESS_MISMATCH")

    def test_does_not_flag_when_connection_signedness_is_unresolvable(
        self, lint_inline_case: Callable[[dict[str, str]], LintCaseResult]
    ) -> None:
        # With no implicit nets an undeclared identifier has no type: the signedness is not judged, and
        # `PORT_CONNECTION_WIDTH_UNKNOWN` reports the connection.
        result = lint_inline_case(
            {
                "top.sv": """
                `default_nettype none
                module child(input signed [3:0] a);
                endmodule
                module top;
                  child u1(.a(undeclared_sig));
                endmodule
                """
            }
        )

        result.expect_no_code("PORT_CONNECTION_SIGNEDNESS_MISMATCH")
