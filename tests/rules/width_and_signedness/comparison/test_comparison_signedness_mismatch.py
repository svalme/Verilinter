import pytest

from src.pkg.rules.width_and_signedness.comparison_stage2_rules import ComparisonSignednessMismatchStage2Rule as ComparisonSignednessMismatchRule
from tests.support.assignment_width_helpers import _diagnostics as _run


def _diagnostics(condition: str) -> list[dict]:
    code = f"""
    module top;
      wire [3:0] u;
      wire [3:0] v;
      wire [7:0] w;
      wire signed [3:0] s;
      wire signed [7:0] sw;
      parameter P = 1;
      wire out;
      assign out = ({condition});
    endmodule
    """
    return _run(code, "COMPARISON_SIGNEDNESS_MISMATCH")


class TestComparisonSignednessMismatchRule:
    def test_rule_metadata(self) -> None:
        rule = ComparisonSignednessMismatchRule()
        assert rule.code == "COMPARISON_SIGNEDNESS_MISMATCH"
        assert rule.category == "rtl_correctness"

    @pytest.mark.parametrize("condition", ['u < s', 's >= u', 'u > sw', 'u == sw', 'w != s'])
    def test_flags(self, condition: str) -> None:
        assert len(_diagnostics(condition)) == 1

    @pytest.mark.parametrize("condition", ['u < v', 's < sw', 'u == s', 's < 0', "u < 4'd3", 'u == v', 'u < w', 's < 5', 'u < P', 'P > u'])
    def test_ignores(self, condition: str) -> None:
        assert _diagnostics(condition) == []
