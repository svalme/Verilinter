"""The declarator queries that decide what a declarator is look only inside its own declaration.

Each query below keeps the answer of the version that climbed until it found a stop kind (`_old_*`, copied here as the
reference). They are compared on every declarator of a design that holds each declaration form, and the number of
steps a query takes must not depend on how deep the declaration sits."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze
from src.pkg.handlers.declarations import declarator_handler
from src.pkg.handlers.declarations.declarator_handler import DeclaratorHandler
from src.pkg.parser._syntax_queries import declarators
from src.pkg.parser.node_access import kind_of
from src.pkg.parser.syntax_kinds import (
    ALL_PORT_DECLARATION_KINDS,
    ANSI_PORT_KINDS,
    DATA_DECLARATION_KINDS,
    ENUM_TYPE_KIND,
    INTERFACE_PORT_HEADER_KIND,
    LOCALPARAM_TOKEN_KIND,
    NET_DECLARATION_KINDS,
    PARAMETER_DECLARATION_KIND,
    PARAMETER_DECLARATION_KINDS,
    PARAMETER_DECLARATION_STATEMENT_KIND,
    PORT_DECLARATION_KIND,
    STRUCT_UNION_MEMBER_KIND,
)

DESIGN = """
interface bus_if; logic v; modport mp(input v); endinterface
package pkg; typedef enum logic [1:0] {P_A, P_B} p_t; localparam int PL = 3; endpackage
module sub #(parameter int W = 4, localparam int LW = W + 1, parameter type T = logic)
  (input logic [W-1:0] a, output wire [LW-1:0] y, inout tri z, bus_if.mp bus, input b, c);
  typedef enum logic [1:0] {S_A, S_B = 2} st_t;
  typedef struct packed { logic [3:0] f; logic g; } rec_t;
  typedef union packed { logic [7:0] u; logic [1:0][3:0] w; } un_t;
  parameter int NP = 2;
  localparam int NL = NP * 2;
  localparam enum {L_X, L_Y} L_E = L_X;
  wire [3:0] n0, n1;
  logic [3:0] v0, v1;
  reg r0;
  rec_t rec;
  struct packed { logic p; logic q; } anon;
  enum logic {E_ON, E_OFF} var_e;
  pkg::p_t pv;
  bus_if bif ();
  function automatic logic [3:0] f(input logic [3:0] fa, fb, output logic fo);
    logic [3:0] fl;
    fo = fa[0];
    return fa + fb;
  endfunction
  task automatic tk(input int ta, output int to);
    int tl;
    to = ta;
  endtask
  if (NP > 1) begin : g0
    wire gw;
    logic gv;
    localparam int GL = 1;
    if (NL > 1) begin : g1
      wire hw;
      logic hv;
      localparam int HL = 2;
      for (genvar gi = 0; gi < 2; gi++) begin : g2
        wire iw;
        logic iv;
        parameter int IP = gi;
      end
    end
  end
  always_comb begin
    int bl;
    bl = 1;
  end
  assign y = {LW{a[0]}};
endmodule
module top(input logic clk, output logic o);
  wire [3:0] y;
  sub u (.a(4'd0), .y(y), .z(), .bus(), .b(clk), .c(clk));
  assign o = y[0];
endmodule
module old_style(a, b, y);
  input a;
  input [3:0] b;
  output y;
  wire w;
  reg [1:0] q;
  parameter int OP = 1;
  assign y = a & b[0] & w;
endmodule
"""


def _old_is_port(ctx) -> bool:
    for ancestor in ctx.iter_ancestors():
        kind = kind_of(ancestor.raw)
        if kind in ALL_PORT_DECLARATION_KINDS:
            return True
        if kind in DATA_DECLARATION_KINDS:
            return False
    return False


def _old_is_parameter(ctx) -> bool:
    for ancestor in ctx.iter_ancestors():
        kind = kind_of(ancestor.raw)
        if kind in PARAMETER_DECLARATION_KINDS:
            return True
        if kind in DATA_DECLARATION_KINDS or kind in ALL_PORT_DECLARATION_KINDS or kind in NET_DECLARATION_KINDS:
            return False
    return False


def _old_is_enum_member(ctx) -> bool:
    for ancestor in ctx.iter_ancestors():
        kind = kind_of(ancestor.raw)
        if kind == ENUM_TYPE_KIND:
            return True
        if (
            kind in DATA_DECLARATION_KINDS
            or kind in PARAMETER_DECLARATION_KINDS
            or kind in ALL_PORT_DECLARATION_KINDS
            or kind in NET_DECLARATION_KINDS
        ):
            return False
    return False


def _old_is_struct_or_union_member(ctx) -> bool:
    for ancestor in ctx.iter_ancestors():
        kind = kind_of(ancestor.raw)
        if kind == STRUCT_UNION_MEMBER_KIND:
            return True
        if (
            kind in DATA_DECLARATION_KINDS
            or kind in PARAMETER_DECLARATION_KINDS
            or kind in ALL_PORT_DECLARATION_KINDS
            or kind in NET_DECLARATION_KINDS
        ):
            return False
    return False


def _old_is_localparam(ctx) -> bool:
    for ancestor in ctx.iter_ancestors():
        raw = ancestor.raw
        kind = kind_of(raw)
        if kind == PARAMETER_DECLARATION_STATEMENT_KIND:
            if kind_of(getattr(getattr(raw, "parameter", None), "keyword", None)) == LOCALPARAM_TOKEN_KIND:
                return True
        elif kind == PARAMETER_DECLARATION_KIND:
            if kind_of(getattr(raw, "keyword", None)) == LOCALPARAM_TOKEN_KIND:
                return True
        if kind in DATA_DECLARATION_KINDS or kind in ALL_PORT_DECLARATION_KINDS or kind in NET_DECLARATION_KINDS:
            return False
    return False


def _old_interface_port_header(ctx) -> bool:
    """Whether the first port above the declarator has an interface header: the part of the interface-type query that
    climbs."""
    for ancestor in ctx.iter_ancestors():
        raw = ancestor.raw
        if kind_of(raw) in ANSI_PORT_KINDS or kind_of(raw) == PORT_DECLARATION_KIND:
            return kind_of(getattr(raw, "header", None)) == INTERFACE_PORT_HEADER_KIND
    return False


def _new_interface_port_header(ctx) -> bool:
    for ancestor in declarators.declaration_ancestors(ctx):
        raw = ancestor.raw
        if kind_of(raw) in ANSI_PORT_KINDS or kind_of(raw) == PORT_DECLARATION_KIND:
            return kind_of(getattr(raw, "header", None)) == INTERFACE_PORT_HEADER_KIND
    return False


PAIRS = {
    "port": (_old_is_port, declarators.declarator_is_port),
    "parameter": (_old_is_parameter, declarators.declarator_is_parameter),
    "enum member": (_old_is_enum_member, declarators.declarator_is_enum_member),
    "struct or union member": (_old_is_struct_or_union_member, declarators.declarator_is_struct_or_union_member),
    "localparam": (_old_is_localparam, declarators.declarator_is_localparam),
    "interface port header": (_old_interface_port_header, _new_interface_port_header),
}


def _run_with(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, source: str, observe) -> None:
    real = DeclaratorHandler.update_context

    def observing(self, ctx, vnode, symbol_table):
        if declarators.declarator_name(vnode.raw):
            observe(ctx)
        return real(self, ctx, vnode, symbol_table)

    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "design.sv"
    path.write_bytes(source.encode("utf-8"))
    with monkeypatch.context() as patch:
        patch.setattr(DeclaratorHandler, "update_context", observing)
        analyze([path], jobs=1, use_cache=False)


def test_each_query_gives_the_answer_of_the_climb_it_replaced(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    seen = {name: {True: 0, False: 0} for name in PAIRS}

    def observe(ctx) -> None:
        for name, (old, new) in PAIRS.items():
            expected = old(ctx)
            assert new(ctx) == expected, name
            seen[name][expected] += 1

    _run_with(monkeypatch, tmp_path, DESIGN, observe)
    # the design holds both answers for every query, so a query that always answered one way would show here
    for name, counts in seen.items():
        assert counts[True] > 0 and counts[False] > 0, (name, counts)


def _depth_source(depth: int) -> str:
    opening = "".join(f"  if (P) begin : g{i}\n" for i in range(depth))
    body = "    wire w;\n    logic v;\n    localparam int Q = 1;\n"
    closing = "  end\n" * depth
    return (
        "module top(input logic clk, output logic y);\n  localparam int P = 1;\n"
        f"{opening}{body}{closing}  assign y = clk;\nendmodule\n"
    )


def test_the_steps_of_the_queries_do_not_grow_with_the_depth_of_the_declaration(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    steps: dict[int, int] = {}
    for depth in (4, 8, 16):
        taken = 0

        def observe(ctx) -> None:
            nonlocal taken
            real_iter = type(ctx).iter_ancestors

            def counting(include_self: bool = False):
                nonlocal taken
                for ancestor in real_iter(ctx, include_self):
                    taken += 1
                    yield ancestor

            ctx.iter_ancestors = counting
            try:
                for _name, (_old, new) in PAIRS.items():
                    new(ctx)
            finally:
                del ctx.iter_ancestors

        _run_with(monkeypatch, tmp_path / f"d{depth}", _depth_source(depth), observe)
        steps[depth] = taken
    # the declarators of the design are the same at every depth, only the nest around them grows
    assert steps[4] == steps[8] == steps[16], steps
