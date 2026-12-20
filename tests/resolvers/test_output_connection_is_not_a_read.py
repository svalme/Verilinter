"""A signal connected to an output port is written there, not read: the connection does not count as a read of it.

The walk records the expression of every port connection as a read, because it does not yet know the port's direction.
Once the direction is known an output connection stops counting, and an input connection, an inout connection and a read
elsewhere keep counting.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze

CHILD = """module child(input logic i, output logic o);
  assign o = i;
endmodule
"""


def _symbols(tmp_path: Path, body: str) -> dict:
    path = tmp_path / "a.sv"
    path.write_text(CHILD + "module top(input logic clk, input logic d);\n" + body + "endmodule\n", encoding="utf-8")
    result = analyze([path])
    return {name: symbol for name, symbol in result.symbol_table.modules["top"][0].symbols.items()}


def _codes(tmp_path: Path, body: str) -> list[str]:
    path = tmp_path / "a.sv"
    path.write_text(CHILD + "module top(input logic clk, input logic d);\n" + body + "endmodule\n", encoding="utf-8")
    return [finding["code"] for finding in analyze([path]).diagnostics]


def test_a_signal_only_connected_to_an_output_port_is_not_read(tmp_path: Path) -> None:
    symbols = _symbols(tmp_path, "  logic x;\n  child u (.i(d), .o(x));\n")

    assert (symbols["x"].is_read, symbols["x"].read_count) == (False, 0)


def test_a_signal_connected_to_an_input_port_is_read(tmp_path: Path) -> None:
    symbols = _symbols(tmp_path, "  logic x;\n  logic y;\n  assign x = d;\n  child u (.i(x), .o(y));\n")

    assert (symbols["x"].is_read, symbols["x"].read_count) == (True, 1)


def test_a_signal_connected_to_an_output_port_and_read_elsewhere_is_still_read(tmp_path: Path) -> None:
    symbols = _symbols(tmp_path, "  logic x;\n  logic z;\n  child u (.i(d), .o(x));\n  assign z = x;\n")

    assert (symbols["x"].is_read, symbols["x"].read_count) == (True, 1)


def test_two_output_connections_to_one_signal_take_back_both_reads(tmp_path: Path) -> None:
    symbols = _symbols(tmp_path, "  logic x;\n  child u1 (.i(d), .o(x));\n  child u2 (.i(d), .o(x));\n")

    assert (symbols["x"].is_read, symbols["x"].read_count) == (False, 0)


def test_the_index_of_an_output_connection_is_a_read_of_the_index(tmp_path: Path) -> None:
    symbols = _symbols(tmp_path, "  logic [3:0] m;\n  logic [1:0] idx;\n  assign idx = {d, d};\n  child u (.i(d), .o(m[idx]));\n")

    assert symbols["idx"].is_read and not symbols["m"].is_read


def test_a_connection_to_a_module_that_is_not_defined_stays_a_read(tmp_path: Path) -> None:
    path = tmp_path / "a.sv"
    path.write_text("module top(input logic d);\n  logic x;\n  unknown_module u (.o(x));\nendmodule\n", encoding="utf-8")

    symbol = analyze([path]).symbol_table.modules["top"][0].symbols["x"]

    assert symbol.is_read


def test_an_unread_output_net_is_reported_once_and_a_net_read_once_elsewhere_is_not(tmp_path: Path) -> None:
    assert _codes(tmp_path, "  logic x;\n  child u (.i(d), .o(x));\n").count("UNREAD_INSTANCE_OUTPUT") == 1
    assert "UNREAD_INSTANCE_OUTPUT" not in _codes(tmp_path, "  logic x;\n  logic z;\n  child u (.i(d), .o(x));\n  assign z = x;\n")


def test_a_variable_written_locally_and_driven_by_an_output_port_is_reported_as_write_only(tmp_path: Path) -> None:
    codes = _codes(tmp_path, "  logic x;\n  child u (.i(d), .o(x));\n  always_ff @(posedge clk) x <= d;\n")

    assert "NO_WRITE_ONLY_VARIABLE" in codes
