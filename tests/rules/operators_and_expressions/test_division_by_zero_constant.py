import pytest

from src.pkg.handlers.register_handlers import *
from src.pkg.rules.operators_and_expressions.division_by_zero_constant import DivisionByZeroConstantRule
from tests.support.assignment_width_helpers import _diagnostics as _run

CODE = "DIVISION_BY_ZERO_CONSTANT"


def _diagnostics(code: str) -> list[dict]:
    return _run(code, CODE)


class TestDivisionByZeroConstantRule:
    @pytest.fixture
    def rule(self) -> DivisionByZeroConstantRule:
        return DivisionByZeroConstantRule()

    def test_rule_has_correct_code(self, rule: DivisionByZeroConstantRule) -> None:
        assert rule.code == "DIVISION_BY_ZERO_CONSTANT"

    def test_flags_division_by_unsized_zero(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] x;
              wire [7:0] y;
              assign y = x / 0;
            endmodule
            """
        )

        assert len(diagnostics) == 1

    def test_flags_modulo_by_sized_zero(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] x;
              wire [7:0] y;
              assign y = x % 4'd0;
            endmodule
            """
        )

        assert len(diagnostics) == 1

    def test_does_not_flag_division_by_nonzero_constant(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] x;
              wire [7:0] y;
              assign y = x / 2;
            endmodule
            """
        )

        assert diagnostics == []

    def test_does_not_flag_division_by_variable(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              wire [7:0] x;
              wire [7:0] n;
              wire [7:0] y;
              assign y = x / n;
            endmodule
            """
        )

        assert diagnostics == []
