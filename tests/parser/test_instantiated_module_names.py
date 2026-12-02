"""Equivalence and structural coverage of `instantiated_module_names`.

The pruned container walk in `module_ports._iter_instantiations` must return the exact same sorted module names as an
unpruned walk over the full syntax tree across every structural container where a `HierarchyInstantiation` can appear
(top-level and nested modules, interfaces, programs, checkers, `generate` regions, bare generate blocks, `for`/`if`/
`else if`/`else`/`case` generates and `bind` directives), while skipping procedural blocks, expressions and port lists.
"""
from __future__ import annotations

import pytest

from src.pkg.parser._syntax_queries.instantiation import instantiation_type_name
from src.pkg.parser._syntax_queries.module_ports import _instantiation_container_children, instantiated_module_names
from src.pkg.parser._syntax_queries.shared import raw_node_children
from src.pkg.parser.parse import parse_text
from src.pkg.parser.syntax_kinds import HIERARCHY_INSTANTIATION_KIND
from src.pkg.parser.traversal.preorder import preorder


def _unpruned_instantiated_module_names(source: str) -> list[str]:
    tree = parse_text(source)
    names = {
        instantiation_type_name(node)
        for node in preorder(tree.root, raw_node_children)
        if getattr(node, "kind", None) == HIERARCHY_INSTANTIATION_KIND
    }
    return sorted(name for name in names if name)


CASES: list[tuple[str, str, list[str]]] = [
    (
        "single_module_root",
        """
module top(input logic a, output logic y);
  sub_a u0(.a(a), .y(y));
  sub_b #(.W(8)) u1[1:0] (.a(a));
endmodule
""",
        ["sub_a", "sub_b"],
    ),
    (
        "generate_constructs_matrix",
        """
module top #(parameter int SEL = 1) (input logic a);
  direct_sub u_direct(.a(a));
  generate
    if (SEL == 1) begin : g_then
      if_then_sub u_then(.a(a));
    end else if (SEL == 2) begin : g_elseif
      elseif_sub u_elseif(.a(a));
    end else begin : g_else
      else_sub u_else(.a(a));
    end
    for (genvar i = 0; i < 2; i = i + 1) begin : g_for
      for_block_sub u_for(.a(a));
    end
    case (SEL)
      1: case_bare_sub u_c1(.a(a));
      2, 3: begin : g_c2
        case_block_sub u_c2(.a(a));
      end
      default: begin : g_def
        case_default_sub u_cd(.a(a));
      end
    endcase
  endgenerate
  if (SEL) bare_if_sub u_bi(.a(a));
  for (genvar j = 0; j < 2; j = j + 1) bare_for_sub u_bf(.a(a));
  begin : g_bare_block
    bare_block_sub u_bb(.a(a));
  end
endmodule
""",
        [
            "bare_block_sub",
            "bare_for_sub",
            "bare_if_sub",
            "case_bare_sub",
            "case_block_sub",
            "case_default_sub",
            "direct_sub",
            "else_sub",
            "elseif_sub",
            "for_block_sub",
            "if_then_sub",
        ],
    ),
    (
        "nested_module_interface_program_checker_and_bind",
        """
interface my_ifc;
  ifc_sub u_if();
endinterface

program my_prog;
  prog_sub u_pg();
endprogram

checker my_chk(input logic a);
  chk_sub u_ck();
endchecker

module outer;
  module inner;
    nested_mod_sub u_nm();
  endmodule
  bind outer mod_bound_sub u_mb();
  if (1) begin : g_bind
    bind outer gen_bound_sub u_gb();
  end
endmodule

bind outer top_bound_sub u_tb();
""",
        ["chk_sub", "gen_bound_sub", "ifc_sub", "mod_bound_sub", "nested_mod_sub", "prog_sub", "top_bound_sub"],
    ),
    (
        "procedural_package_class_and_functions_have_none",
        """
package my_pkg;
  function automatic int add(int x, int y);
    return x + y;
  endfunction
endpackage

module no_inst(input logic clk, input logic [7:0] a, output logic [7:0] y);
  function automatic logic [7:0] inc(logic [7:0] v);
    return v + 8'd1;
  endfunction
  assign y = inc(a);
  always_ff @(posedge clk) begin
    if (a != 8'd0) begin
      y <= a + 8'd2;
    end
  end
endmodule
""",
        [],
    ),
]


@pytest.mark.parametrize(("name", "source", "expected"), CASES, ids=[case[0] for case in CASES])
def test_instantiated_module_names_matches_unpruned_walk(name: str, source: str, expected: list[str]) -> None:
    tree = parse_text(source)

    assert instantiated_module_names(tree) == expected
    assert instantiated_module_names(tree) == _unpruned_instantiated_module_names(source)


def test_pruned_walk_skips_procedural_blocks_assignments_and_instantiation_ports() -> None:
    source = """
module top(input logic [7:0] a, output logic [7:0] y);
  sub u_sub(.a(a + 8'd1), .y(y));
  assign y = a + 8'd2;
  always_comb begin
    y = a + 8'd3;
  end
endmodule
"""
    tree = parse_text(source)
    members = list(getattr(tree.root, "members", ()))

    assert len(members) == 3
    for member in members:
        assert _instantiation_container_children(member) == []
