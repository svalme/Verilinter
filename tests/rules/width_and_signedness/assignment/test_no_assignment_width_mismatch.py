"""ASSIGNMENT_WIDTH_MISMATCH and ASSIGNMENT_SIGNEDNESS_MISMATCH."""
import pytest
from src.pkg.handlers.register_handlers import *
from src.pkg.rules.width_and_signedness.assignment_stage2_rules import (
    AssignmentSignednessMismatchStage2Rule as NoAssignmentSignednessMismatchRule,
    AssignmentWidthMismatchStage2Rule as NoAssignmentWidthMismatchRule,
)
from tests.support.assignment_width_helpers import _diagnostics


class TestNoAssignmentWidthMismatchRule:
    @pytest.fixture
    def rule(self) -> NoAssignmentWidthMismatchRule:
        return NoAssignmentWidthMismatchRule()

    def test_rule_has_correct_code(self, rule: NoAssignmentWidthMismatchRule) -> None:
        assert rule.code == "ASSIGNMENT_WIDTH_MISMATCH"

    def test_flags_narrower_identifier_assigned_to_wider_target(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] x;
              wire [3:0] y;
              assign x = y;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert len(diagnostics) == 1

    def test_flags_mismatched_sized_literal(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              reg [7:0] x;
              always @(*) begin
                x = 4'hF;
              end
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert len(diagnostics) == 1

    def test_does_not_flag_matching_widths(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] x;
              wire [7:0] y;
              assign x = y;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert diagnostics == []

    def test_does_not_flag_unsized_literal_rhs(self) -> None:
        """An unsized literal has no recoverable width -- NO_UNSIZED_LITERAL's
        concern, not this rule's; must not double-report."""
        diagnostics = _diagnostics(
            """
            module top;
              reg [7:0] x;
              always @(*) begin
                x = 5;
              end
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert diagnostics == []

    def test_does_not_flag_for_loop_header(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              reg [3:0] i;
              reg x;
              always @(*) begin
                for (i = 0; i < 4; i = i + 1) begin
                  x = 1'b1;
                end
              end
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert diagnostics == []

    def test_flags_concatenation_with_unsized_literal_member(self) -> None:
        """IEEE 1800 sizes an unsized literal used as a concatenation member
        to exactly 32 bits, not the context-determined width a top-level
        unsized RHS gets -- without that override, this member's unrecoverable
        width would make the *entire* concatenation's width unrecoverable,
        silencing the check instead of reporting the enormous mismatch."""
        diagnostics = _diagnostics(
            """
            module top;
              wire [3:0] a;
              wire [7:0] x;
              assign x = {a, 5};
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert len(diagnostics) == 1

    def test_flags_replication_of_unsized_literal(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] x;
              assign x = {4{1}};
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert len(diagnostics) == 1

    def test_does_not_flag_concatenation_with_matching_total_width(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [3:0] a;
              wire [3:0] b;
              wire [7:0] x;
              assign x = {a, b};
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert diagnostics == []

    def test_flags_bit_select_rhs_narrower_than_target(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [3:0] x;
              assign x = a[2];
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert len(diagnostics) == 1

    def test_does_not_flag_bit_select_rhs_matching_single_bit_target(self) -> None:
        # Boundary: a bit-select is always exactly 1 bit wide.
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire x;
              assign x = a[2];
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert diagnostics == []

    def test_flags_part_select_rhs_narrower_than_target(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [7:0] x;
              assign x = a[3:0];
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert len(diagnostics) == 1

    def test_does_not_flag_part_select_rhs_matching_width(self) -> None:
        # Boundary: the part-select's width exactly equals the target's.
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [3:0] x;
              assign x = a[3:0];
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert diagnostics == []

    def test_flags_mismatch_in_nonblocking_assignment(self) -> None:
        diagnostics = _diagnostics(
            """
            module top(input clk);
              reg [7:0] x;
              reg [3:0] y;
              always @(posedge clk) begin
                x <= y;
              end
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert len(diagnostics) == 1

    def test_flags_mismatch_behind_arithmetic_expression(self) -> None:
        # The width of the sum is the compiler's, so an 8-bit sum into a 4-bit target is reported.
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [7:0] b;
              wire [3:0] x;
              assign x = a + b;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert len(diagnostics) == 1

    def test_flags_declarator_initializer_width_mismatch(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [3:0] a;
              wire [7:0] b = a;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert len(diagnostics) == 1

    def test_parameter_declarator_initializer_not_flagged(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              localparam [7:0] A = 4'h5;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )

        assert diagnostics == []


class TestNoAssignmentSignednessMismatchRule:
    @pytest.fixture
    def rule(self) -> NoAssignmentSignednessMismatchRule:
        return NoAssignmentSignednessMismatchRule()

    def test_rule_has_correct_code(self, rule: NoAssignmentSignednessMismatchRule) -> None:
        assert rule.code == "ASSIGNMENT_SIGNEDNESS_MISMATCH"

    def test_flags_signed_target_assigned_unsigned_identifier(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire signed [7:0] x;
              wire [7:0] y;
              assign x = y;
            endmodule
            """,
            "ASSIGNMENT_SIGNEDNESS_MISMATCH",
        )

        assert len(diagnostics) == 1

    def test_flags_unsigned_target_assigned_signed_identifier(self) -> None:
        # Reverse direction of test_flags_signed_target_assigned_unsigned_identifier.
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] x;
              wire signed [7:0] y;
              assign x = y;
            endmodule
            """,
            "ASSIGNMENT_SIGNEDNESS_MISMATCH",
        )

        assert len(diagnostics) == 1

    def test_does_not_flag_matching_signedness(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire signed [7:0] x;
              wire signed [7:0] y;
              assign x = y;
            endmodule
            """,
            "ASSIGNMENT_SIGNEDNESS_MISMATCH",
        )

        assert diagnostics == []

    def test_flags_declarator_initializer_signedness_mismatch(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire signed [7:0] b = a;
            endmodule
            """,
            "ASSIGNMENT_SIGNEDNESS_MISMATCH",
        )

        assert len(diagnostics) == 1


class TestConcatenatedAssignmentTarget:
    def test_does_not_flag_concatenation_target_matching_width(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [3:0] a;
              wire [3:0] b;
              wire [7:0] c;
              assign {a, b} = c;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert diagnostics == []

    def test_flags_concatenation_target_too_narrow_rhs(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [3:0] a;
              wire [3:0] b;
              wire [5:0] c;
              assign {a, b} = c;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert len(diagnostics) == 1

        trunc_diags = _diagnostics(
            """
            module top;
              wire [3:0] a;
              wire [3:0] b;
              wire [5:0] c;
              assign {a, b} = c;
            endmodule
            """,
            "ASSIGNMENT_TRUNCATION",
        )
        assert trunc_diags == []

    def test_flags_concatenation_target_too_wide_rhs_truncation(self) -> None:
        width_diags = _diagnostics(
            """
            module top;
              wire [3:0] a;
              wire [3:0] b;
              wire [9:0] c;
              assign {a, b} = c;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert len(width_diags) == 1

        trunc_diags = _diagnostics(
            """
            module top;
              wire [3:0] a;
              wire [3:0] b;
              wire [9:0] c;
              assign {a, b} = c;
            endmodule
            """,
            "ASSIGNMENT_TRUNCATION",
        )
        assert len(trunc_diags) == 1

    def test_concatenation_target_with_bit_and_part_selects(self) -> None:
        match_diags = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [7:0] b;
              wire [5:0] c;
              assign {a[3:0], b[1:0]} = c;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert match_diags == []

        mismatch_diags = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [7:0] b;
              wire [7:0] c;
              assign {a[3:0], b[1:0]} = c;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert len(mismatch_diags) == 1

    def test_concatenation_target_nested_matching_and_mismatch(self) -> None:
        match_diags = _diagnostics(
            """
            module top;
              wire [1:0] a;
              wire [1:0] b;
              wire [3:0] c;
              wire [7:0] d;
              assign {{a, b}, c} = d;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert match_diags == []

        mismatch_diags = _diagnostics(
            """
            module top;
              wire [1:0] a;
              wire [1:0] b;
              wire [3:0] c;
              wire [5:0] d;
              assign {{a, b}, c} = d;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert len(mismatch_diags) == 1

    def test_concatenation_target_procedural_assignments(self) -> None:
        match_diags = _diagnostics(
            """
            module top (input logic clk);
              logic [3:0] a;
              logic [3:0] b;
              logic [7:0] c;
              always_ff @(posedge clk) begin
                {a, b} <= c;
              end
              always_comb begin
                {a, b} = c;
              end
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert match_diags == []

        mismatch_diags = _diagnostics(
            """
            module top (input logic clk);
              logic [3:0] a;
              logic [3:0] b;
              logic [9:0] c;
              always_ff @(posedge clk) begin
                {a, b} <= c;
              end
              always_comb begin
                {a, b} = c;
              end
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert len(mismatch_diags) == 2

    def test_concatenation_target_index_selector_width_mismatch(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              logic [31:0] array [5];
              bit [1:0] wr_addr;
              wire [31:0] b;
              wire [63:0] val;
              assign {array[wr_addr], b} = val;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert len(diagnostics) == 1

    def test_concatenation_target_does_not_flag_signedness_mismatch(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire signed [3:0] a;
              wire signed [3:0] b;
              wire signed [7:0] c;
              assign {a, b} = c;
            endmodule
            """,
            "ASSIGNMENT_SIGNEDNESS_MISMATCH",
        )
        assert diagnostics == []

    def test_concatenation_target_unresolved_member_skips_cleanly(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              reg [3:0] a;
              always @(*) {a, unknown_member} = 8'h0;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert diagnostics == []

    def test_concatenation_target_with_an_implicit_net_is_one_bit_wider(self) -> None:
        # a continuous assignment declares an undeclared target name as a one-bit net, so the target is five bits wide
        diagnostics = _diagnostics(
            """
            module top;
              wire [3:0] a;
              assign {a, unknown_member} = 8'h0;
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert len(diagnostics) == 1

    def test_parameterized_unpacked_dimension_index_selector_width_mismatch(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              localparam DEPTH = 16;
              reg [7:0] mem [0:DEPTH-1];
              reg [1:0] idx;
              wire [7:0] val;
              always @(*) begin
                mem[idx] = val;
              end
            endmodule
            """,
            "ASSIGNMENT_WIDTH_MISMATCH",
        )
        assert len(diagnostics) == 1


class TestUntypedParameterRightHandSide:
    def test_untyped_localparam_assigned_to_a_register_is_not_a_mismatch(self) -> None:
        code = """
module t;
  localparam STATE_FETCH = 8'b00000100;
  reg [7:0] state;
  always @* begin
    state = STATE_FETCH;
  end
endmodule
"""
        assert _diagnostics(code, "ASSIGNMENT_WIDTH_MISMATCH") == []


class TestNamedTypeElementRightHandSide:
    def test_element_of_a_packed_array_of_a_named_type_is_not_a_mismatch(self) -> None:
        code = """
module t #(parameter int unsigned N = 2);
  typedef logic [1:0] sel_t;
  sel_t [N-1:0] sel;
  logic [1:0] y;
  assign y = sel[1];
endmodule
"""
        assert _diagnostics(code, "ASSIGNMENT_WIDTH_MISMATCH") == []

    def test_element_of_an_unpacked_array_of_a_named_type_is_not_a_mismatch(self) -> None:
        code = """
module t;
  typedef logic [1:0] sel_t;
  sel_t sel [0:3];
  logic [1:0] y;
  assign y = sel[1];
endmodule
"""
        assert _diagnostics(code, "ASSIGNMENT_WIDTH_MISMATCH") == []

    def test_element_of_an_array_of_a_declared_vector_is_still_compared(self) -> None:
        code = """
module t;
  logic [1:0] sel [0:3];
  logic [3:0] y;
  assign y = sel[1];
endmodule
"""
        assert len(_diagnostics(code, "ASSIGNMENT_WIDTH_MISMATCH")) == 1


class TestUnsizedLiteralSignedness:
    def test_unsized_literal_assigned_to_an_unsigned_register_is_not_a_signedness_mismatch(self) -> None:
        code = """
module t;
  reg r;
  always @* begin
    r = 0;
  end
endmodule
"""
        assert _diagnostics(code, "ASSIGNMENT_SIGNEDNESS_MISMATCH") == []

    def test_unsized_literal_assigned_to_an_integer_is_not_a_signedness_mismatch(self) -> None:
        code = """
module t;
  integer i;
  always @* begin
    i = 0;
  end
endmodule
"""
        assert _diagnostics(code, "ASSIGNMENT_SIGNEDNESS_MISMATCH") == []

    def test_signed_vector_assigned_to_an_unsigned_register_is_still_a_mismatch(self) -> None:
        code = """
module t;
  reg [3:0] r;
  reg signed [3:0] s;
  always @* begin
    r = s;
  end
endmodule
"""
        assert len(_diagnostics(code, "ASSIGNMENT_SIGNEDNESS_MISMATCH")) == 1

    def test_shifted_unsized_literal_is_not_a_signedness_mismatch(self) -> None:
        code = """
module t;
  reg [31:0] mask;
  reg [2:0] n;
  always @* begin
    mask = 1 << n;
  end
endmodule
"""
        assert _diagnostics(code, "ASSIGNMENT_SIGNEDNESS_MISMATCH") == []
