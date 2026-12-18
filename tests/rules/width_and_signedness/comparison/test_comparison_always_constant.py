import pytest

from src.pkg.rules.width_and_signedness.comparison_stage2_rules import ComparisonAlwaysConstantStage2Rule as ComparisonAlwaysConstantRule
from tests.support.assignment_width_helpers import _diagnostics as _run


def _diagnostics(condition: str) -> list[dict]:
    code = f"""
    module top;
      bit [2:0] u;
      reg [3:0] r;
      int s;
      localparam P = 3;
      initial begin
        if ({condition}) $stop;
      end
    endmodule
    """
    return _run(code, "COMPARISON_ALWAYS_CONSTANT")


class TestComparisonAlwaysConstantRule:
    def test_rule_metadata(self) -> None:
        rule = ComparisonAlwaysConstantRule()
        assert rule.code == "COMPARISON_ALWAYS_CONSTANT"
        assert rule.category == "rtl_correctness"

    @pytest.mark.parametrize(
        "condition",
        ["u < 0", "u >= 0", "u > 3'b111", "u > 7", "u <= 7", "r <= 15", "0 > u", "7 < u", "15 >= r", "(u) > 7", "{u, u} > 63"],
    )
    def test_flags_comparison_at_range_limit(self, condition: str) -> None:
        assert len(_diagnostics(condition)) == 1

    @pytest.mark.parametrize(
        "condition",
        ["u > 6", "u < 7", "u >= 1", "u <= 6", "r < 15", "u == 0", "u != 7", "s < 0", "s >= 0", "u < r", "u > 8", "(u + u) > 7", "(r + r) <= 15", "(u * u) > 7", "P > 1", "P < 0"],
    )
    def test_ignores_comparison_that_can_vary_or_is_not_a_boundary(self, condition: str) -> None:
        assert _diagnostics(condition) == []

    @pytest.mark.parametrize("condition", ["(u + u) < 0", "(r + r) >= 0"])
    def test_flags_lower_bound_of_arithmetic_operand(self, condition: str) -> None:
        assert len(_diagnostics(condition)) == 1


def _count_limits(condition: str) -> int:
    code = f"""
    module top;
      wire signed [3:0] s;
      wire signed [7:0] sw;
      wire [3:0] u;
      wire out;
      assign out = ({condition});
    endmodule
    """
    return len(_run(code, "COMPARISON_ALWAYS_CONSTANT"))


class TestSignedOperandLimits:
    """A signed operand of known width has a smallest and a largest value; a signed constant at one of them gives one outcome."""

    def test_the_limits_of_a_signed_operand_are_reported(self) -> None:
        for condition in ("s > 7", "s <= 7", "s < -8", "s >= -8", "7 < s", "-8 <= s", "sw > 127", "sw < -128"):
            assert _count_limits(condition) == 1, condition

    def test_a_constant_next_to_a_limit_is_not_reported(self) -> None:
        for condition in ("s > 6", "s >= -7", "s < -7", "s <= 6", "s <= -8", "s >= 7", "sw > 7"):
            assert _count_limits(condition) == 0, condition

    def test_an_unsigned_literal_makes_the_comparison_unsigned(self) -> None:
        assert _count_limits("s > 4'd7") == 0
