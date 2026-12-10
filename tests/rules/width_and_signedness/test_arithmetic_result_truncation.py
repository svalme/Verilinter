import pytest

from src.pkg.rules.width_and_signedness.assignment_stage2_rules import ArithmeticResultTruncationStage2Rule
from tests.support.assignment_width_helpers import _diagnostics as _assignment_diagnostics


def _diagnostics(code: str) -> list[dict]:
    return _assignment_diagnostics(code, "ARITHMETIC_RESULT_TRUNCATION")


class TestArithmeticResultTruncationRule:
    @pytest.fixture
    def rule(self) -> ArithmeticResultTruncationStage2Rule:
        return ArithmeticResultTruncationStage2Rule()

    def test_rule_has_correct_code(self, rule: ArithmeticResultTruncationStage2Rule) -> None:
        assert rule.code == "ARITHMETIC_RESULT_TRUNCATION"

    def test_flags_multiply_result_wider_than_target(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [7:0] b;
              wire [7:0] p;
              assign p = a * b;
            endmodule
            """
        )

        assert len(diagnostics) == 1

    def test_flags_add_result_wider_than_target(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [3:0] b;
              wire [3:0] s;
              assign s = a + b;
            endmodule
            """
        )

        assert len(diagnostics) == 1

    def test_does_not_flag_multiply_result_that_fits(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [7:0] b;
              wire [15:0] p;
              assign p = a * b;
            endmodule
            """
        )

        assert diagnostics == []

    def test_does_not_flag_add_result_that_fits(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [7:0] b;
              wire [7:0] s;
              assign s = a + b;
            endmodule
            """
        )

        assert diagnostics == []

    def test_does_not_flag_when_operand_width_unknown(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [7:0] p;
              assign p = a * (b + c);
            endmodule
            """
        )

        assert diagnostics == []

    def test_flags_subtract_result_wider_than_target(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [3:0] b;
              wire [3:0] s;
              assign s = a - b;
            endmodule
            """
        )

        assert len(diagnostics) == 1

    def test_does_not_flag_subtract_result_that_fits(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [7:0] b;
              wire [7:0] s;
              assign s = a - b;
            endmodule
            """
        )

        assert diagnostics == []

    def test_flags_nonblocking_assignment_in_procedural_block(self) -> None:
        diagnostics = _diagnostics(
            """
            module top(input logic clk);
              logic [7:0] a;
              logic [7:0] b;
              logic [7:0] p;
              always_ff @(posedge clk) begin
                p <= a * b;
              end
            endmodule
            """
        )

        assert len(diagnostics) == 1

    def test_flags_nested_arithmetic_expression(self) -> None:
        # The nested product needs 16 bits under the full-product policy.
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [7:0] b;
              wire [7:0] c;
              wire [7:0] p;
              assign p = a * b + c;
            endmodule
            """
        )

        assert len(diagnostics) == 1

    def test_flags_part_select_assignment_target(self) -> None:
        # Compare against the selected target width rather than the base net.
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [7:0] b;
              wire [15:0] p;
              assign p[7:0] = a * b;
            endmodule
            """
        )

        assert len(diagnostics) == 1

    def test_flags_declarator_initializer_truncation(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] a;
              wire [7:0] b;
              wire [7:0] p = a * b;
            endmodule
            """
        )

        assert len(diagnostics) == 1

