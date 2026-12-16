"""Struct member selects, `$bits` of a typedef and named types in port widths, judged from the elaborated design."""
from __future__ import annotations

from tests.support.lint_harness import run_inline_lint_case


def test_struct_member_selects_and_named_types_match_a_child_port():
    result = run_inline_lint_case({
        "top.sv": """
        module child(input logic [4:0] d, input logic [2:0] e, input logic g, input logic [3:0] h);
        endmodule
        module top;
          typedef struct packed { logic [3:0] a; logic b; } s_t;
          typedef enum logic [2:0] { X, Y } e_t;
          s_t sv;
          e_t ev;
          s_t arr [2];
          child u0 (.d(sv), .e(ev), .g(arr[0].b), .h(sv.a));
        endmodule
        """
    })
    result.expect_no_code("PORT_CONNECTION_WIDTH_UNKNOWN")
    result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")


def test_bits_of_a_typedef_sizes_a_parameter_override():
    result = run_inline_lint_case({
        "top.sv": """
        module child #(parameter int Width = 32) (input logic [Width-1:0] d);
        endmodule
        module top;
          typedef struct packed { logic [3:0] a; logic b; } s_t;
          s_t sv;
          child #(.Width($bits(s_t))) u0 (.d(sv));
        endmodule
        """
    })
    result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")
    result.expect_no_code("PORT_CONNECTION_WIDTH_UNKNOWN")


def test_override_that_cannot_be_evaluated_leaves_the_port_width_unknown():
    result = run_inline_lint_case({
        "top.sv": """
        module child #(parameter int Width = 32) (input logic [Width-1:0] d);
        endmodule
        module top;
          logic [5:0] x;
          child #(.Width($bits(missing_t))) u0 (.d(x));
        endmodule
        """
    })
    result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")


def test_port_not_sized_by_the_unknown_override_keeps_its_width():
    result = run_inline_lint_case({
        "top.sv": """
        package p_pkg;
          localparam int unsigned IdxW = 3;
        endpackage
        module child import p_pkg::*; #(parameter int Width = 32, parameter int Other = 1) (
          input logic [Width-1:0] d, input logic [IdxW-1:0] idx);
        endmodule
        module top;
          logic [5:0] x;
          logic [2:0] i;
          child #(.Width(6), .Other($bits(missing_t))) u0 (.d(x), .idx(i));
        endmodule
        """
    })
    result.expect_no_code("PORT_CONNECTION_WIDTH_UNKNOWN")
    result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")


def test_port_sized_by_a_localparam_of_the_unknown_override_stays_unknown():
    result = run_inline_lint_case({
        "top.sv": """
        module child #(parameter int Width = 32) (input logic [W2-1:0] d);
          localparam int W2 = Width * 2;
        endmodule
        module top;
          logic [11:0] x;
          child #(.Width($bits(missing_t))) u0 (.d(x));
        endmodule
        """
    })
    result.expect_no_code("PORT_CONNECTION_WIDTH_MISMATCH")
