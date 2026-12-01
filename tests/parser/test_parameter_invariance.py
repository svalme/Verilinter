"""Tests for parameter invariance and width-affecting parameter detection."""
from __future__ import annotations

import pyslang as sl
import pytest

from src.pkg.parser.elaboration.parameter_invariance import find_width_affecting_parameters


def _compile_first_instance_body(source: str) -> object:
    tree = sl.SyntaxTree.fromText(source)
    compilation = sl.Compilation()
    compilation.addSyntaxTree(tree)
    root = compilation.getRoot()
    assert len(root.topInstances) > 0, "No top instances elaborated"
    return root.topInstances[0].body


def test_module_with_no_parameters_returns_empty_set() -> None:
    body = _compile_first_instance_body(
        """
        module top(input logic [7:0] a, output logic [7:0] b);
          assign b = a;
        endmodule
        """
    )
    width_params = find_width_affecting_parameters(body.definition.syntax, body.parameters)
    assert width_params == frozenset()


def test_metadata_parameters_are_not_width_affecting() -> None:
    body = _compile_first_instance_body(
        """
        module top #(
            parameter int INSTANCE_ID = 1,
            parameter bit DEBUG = 1'b0,
            parameter int unsigned N = 10
        ) (
            input logic [7:0] a,
            output logic [7:0] b
        );
          assign b = a;
        endmodule
        """
    )
    width_params = find_width_affecting_parameters(body.definition.syntax, body.parameters)
    assert width_params == frozenset()


def test_parameter_used_in_port_dimension_is_width_affecting() -> None:
    body = _compile_first_instance_body(
        """
        module top #(
            parameter int W = 8,
            parameter int ID = 5
        ) (
            input logic [W-1:0] a,
            output logic [7:0] b
        );
          assign b = a[7:0];
        endmodule
        """
    )
    width_params = find_width_affecting_parameters(body.definition.syntax, body.parameters)
    assert width_params == frozenset({"W"})


def test_localparam_chain_dependency_is_resolved() -> None:
    body = _compile_first_instance_body(
        """
        module top #(
            parameter int BASE_WIDTH = 4,
            parameter int UNRELATED = 99
        ) (
            input logic [OUT_W-1:0] in_sig
        );
          localparam STEP_W = BASE_WIDTH * 2;
          localparam OUT_W = STEP_W + 1;
          localparam DUMMY = UNRELATED * 10;
        endmodule
        """
    )
    width_params = find_width_affecting_parameters(body.definition.syntax, body.parameters)
    assert width_params == frozenset({"BASE_WIDTH"})


def test_type_parameter_is_always_width_affecting() -> None:
    body = _compile_first_instance_body(
        """
        module top #(
            parameter type T = logic [3:0],
            parameter int ID = 0
        ) (
            input T data_in
        );
        endmodule
        """
    )
    width_params = find_width_affecting_parameters(body.definition.syntax, body.parameters)
    assert "T" in width_params
    assert "ID" not in width_params


def test_untyped_parameter_is_treated_as_width_affecting() -> None:
    body = _compile_first_instance_body(
        """
        module top #(
            parameter UNTYPED = 8,
            parameter int TYPED_ID = 1
        ) (
            output logic y
        );
          assign y = 1'b0;
        endmodule
        """
    )
    width_params = find_width_affecting_parameters(body.definition.syntax, body.parameters)
    assert "UNTYPED" in width_params
    assert "TYPED_ID" not in width_params


def test_cast_expression_parameter_is_width_affecting() -> None:
    body = _compile_first_instance_body(
        """
        module top #(
            parameter int CAST_W = 12,
            parameter int ID = 2
        ) (
            input logic [31:0] in_data,
            output logic [31:0] out_data
        );
          assign out_data = CAST_W'(in_data);
        endmodule
        """
    )
    width_params = find_width_affecting_parameters(body.definition.syntax, body.parameters)
    assert "CAST_W" in width_params
    assert "ID" not in width_params


def _width_params(parameters: str, body: str, ports: str = "input logic a, output logic [7:0] y") -> frozenset[str]:
    instance = _compile_first_instance_body(f"module top #({parameters}) ({ports}); {body} endmodule")
    return find_width_affecting_parameters(instance.definition.syntax, instance.parameters)


def test_replication_count_is_width_affecting() -> None:
    assert _width_params("parameter int N = 2, parameter int ID = 1", "assign y = {N{a}};") == frozenset({"N"})


def test_descending_select_width_is_width_affecting() -> None:
    result = _width_params(
        "parameter int W = 2, parameter int ID = 1",
        "assign y = a[i -: W];",
        "input logic [15:0] a, input int i, output logic [7:0] y",
    )
    assert result == frozenset({"W"})


def test_generate_condition_parameter_is_width_affecting() -> None:
    result = _width_params(
        "parameter int MODE = 0, parameter int ID = 1",
        "if (MODE) begin : g assign y = a; end else begin : h assign y = 8'd0; end",
    )
    assert result == frozenset({"MODE"})


def test_generate_loop_bound_is_width_affecting() -> None:
    result = _width_params(
        "parameter int N = 2, parameter int ID = 1",
        "for (genvar i = 0; i < N; i++) begin : g assign y[i] = a; end",
    )
    assert result == frozenset({"N"})


def test_parameter_passed_to_a_child_is_width_affecting() -> None:
    body = _compile_first_instance_body(
        """
        module child #(parameter int W = 4) (input logic [W-1:0] a); endmodule
        module top #(parameter int P = 2, parameter int ID = 1) (input logic [7:0] a);
          child #(P) u (.a(a[1:0]));
        endmodule
        """
    )
    assert find_width_affecting_parameters(body.definition.syntax, body.parameters) == frozenset({"P"})


def test_parameter_read_in_an_expression_is_width_affecting() -> None:
    assert _width_params("parameter int ID = 1", "assign y = ID;") == frozenset({"ID"})


def test_parameter_in_the_initializer_of_an_unread_localparam_is_not_width_affecting() -> None:
    assert _width_params("parameter int ID = 1", "localparam int UNUSED = ID + 1;") == frozenset()
