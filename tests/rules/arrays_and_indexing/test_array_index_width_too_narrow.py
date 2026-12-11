"""ARRAY_INDEX_WIDTH_TOO_NARROW: an index with fewer bits than the unpacked array dimension needs."""
import pytest
from src.pkg.handlers.register_handlers import *
from src.pkg.rules.arrays_and_indexing.array_index_width_too_narrow import ArrayIndexWidthTooNarrowRule
from tests.support.assignment_width_helpers import _diagnostics


class TestArrayIndexWidthTooNarrowRule:
    @pytest.fixture
    def rule(self) -> ArrayIndexWidthTooNarrowRule:
        return ArrayIndexWidthTooNarrowRule()

    def test_rule_has_correct_code(self, rule: ArrayIndexWidthTooNarrowRule) -> None:
        assert rule.code == "ARRAY_INDEX_WIDTH_TOO_NARROW"

    def test_flags_unpacked_array_narrow_index_select(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              logic [31:0] array [5];
              bit [1:0] rd_addr;
              wire [31:0] rd_value = array[rd_addr];
            endmodule
            """,
            "ARRAY_INDEX_WIDTH_TOO_NARROW",
        )
        assert len(diagnostics) == 1

    def test_does_not_flag_unpacked_array_correct_index_width(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              logic [31:0] array [5];
              bit [1:0] rd_addr;
              wire [31:0] rd_value = array[{1'b0, rd_addr}];
            endmodule
            """,
            "ARRAY_INDEX_WIDTH_TOO_NARROW",
        )
        assert diagnostics == []

    def test_flags_unpacked_array_narrow_index_select_on_lhs(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              logic [31:0] array [5];
              bit [1:0] wr_addr;
              always_comb begin
                array[wr_addr] = 32'h0;
              end
            endmodule
            """,
            "ARRAY_INDEX_WIDTH_TOO_NARROW",
        )
        assert len(diagnostics) == 1

    def test_concatenation_target_index_selector_width_mismatch(self) -> None:
        diagnostics = _diagnostics(
            """
            module top;
              logic [31:0] array [5];
              bit [1:0] wr_addr;
              logic [31:0] b;
              wire [63:0] val;
              always_comb {array[wr_addr], b} = val;
            endmodule
            """,
            "ARRAY_INDEX_WIDTH_TOO_NARROW",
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
            "ARRAY_INDEX_WIDTH_TOO_NARROW",
        )
        assert len(diagnostics) == 1
