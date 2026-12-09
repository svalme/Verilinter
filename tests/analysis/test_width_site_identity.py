"""What names a site: its position (and, for text a macro wrote, where the macro wrote it) and the module that holds it."""
from __future__ import annotations

from pathlib import Path

import pyslang as sl

from src.pkg.source_keys.keys import module_key
from tests.support.width_site_helpers import sites_of, write

FF_MACRO = """`define FF(q, d, r, clk) always_ff @(posedge clk) begin if (!clk) q <= (r); else q <= (d); end
module m(input logic clk, input logic [7:0] dd, output logic [3:0] qq, output logic [3:0] rr);
  `FF(qq, dd, 4'd0, clk)
  `FF(rr, dd, 4'd0, clk)
endmodule
"""


def test_two_assignments_one_macro_use_writes_have_different_positions(tmp_path: Path) -> None:
    sites = sites_of(write(tmp_path, "ff.sv", FF_MACRO))
    assert len(sites) == 4
    positions = [site.position for site in sites]
    assert len(set(positions)) == 4
    assert {position.line for position in positions} == {3, 4}
    assert all(position.origin is not None for position in positions)


def test_text_no_macro_wrote_has_no_origin(tmp_path: Path) -> None:
    text = "module m;\n  logic [7:0] a; logic [3:0] c;\n  assign c = a;\nendmodule\n"
    (site,) = sites_of(write(tmp_path, "plain.sv", text))
    assert site.position.origin is None


def test_a_site_names_its_module(tmp_path: Path) -> None:
    text = (
        "module first; logic [7:0] a; logic [3:0] c; assign c = a; endmodule\n"
        "module second; logic [7:0] a; logic [3:0] c; assign c = a; endmodule\n"
    )
    one, two = sites_of(write(tmp_path, "two.sv", text))
    assert (one.module.name, two.module.name) == ("first", "second")
    assert one.module.key != two.module.key


def test_the_module_of_a_site_is_the_one_a_compilation_gives_its_definition(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        "mods.sv",
        "module leaf #(parameter int N = 4)(input logic [N-1:0] a, output logic [3:0] c);\n  assign c = a;\nendmodule\n"
        "module top; logic [7:0] a; logic [3:0] c; leaf #(.N(8)) u(.a(a), .c(c)); endmodule\n",
    )
    (site,) = sites_of(path)
    manager = sl.SourceManager()
    compilation = sl.Compilation()
    compilation.addSyntaxTree(sl.SyntaxTree.fromFile(str(path), manager))
    keys = {d.name: module_key(manager, d.syntax) for d in compilation.getDefinitions()}
    assert keys["leaf"] == site.module


def test_two_modules_of_one_name_in_two_files_have_different_module_keys(tmp_path: Path) -> None:
    text = "module dup; logic [7:0] a; logic [3:0] c; assign c = a; endmodule\n"
    (one,) = sites_of(write(tmp_path, "one.sv", text))
    (two,) = sites_of(write(tmp_path, "two.sv", text))
    assert one.module.name == two.module.name
    assert one.module.key.path != two.module.key.path


def test_a_module_written_by_a_macro_is_keyed_by_the_macro_use(tmp_path: Path) -> None:
    text = (
        "`define MK(n) module n; logic [7:0] a; logic [3:0] c; assign c = a; endmodule\n"
        "`MK(made)\n"
    )
    (site,) = sites_of(write(tmp_path, "made.sv", text))
    assert site.module.name == "made"
    assert site.module.key.call_site is not None
