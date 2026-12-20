"""Tier 2, descendants only: an edit to the structure of a module (the instances below it) is replayed with the modules below
it, and the stored rows are the rows a whole run stores. Each case edits one file after a first run and compares every stored
row with a fresh whole run; a case that cannot be replayed must take the whole run."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.analysis_store import AnalysisStore
from src.pkg.combos.cache import CombosResult, ElaborationTier
from tests.storage.test_combos_single_file import make, rows, run
from tests.support.width_site_helpers import write

CHILD = """module child #(parameter int N = 4)(input logic [N-1:0] a, output logic [N-1:0] y);
  assign y = a;
endmodule
"""
MID = """module mid #(parameter int W = 8, parameter int K = 1)(input logic [W-1:0] w, output logic [W-1:0] o);
  child #(.N(W)) u(.a(w), .y(o));
endmodule
"""
OTHER = """module other(input logic [1:0] a, output logic [1:0] y);
  child #(.N(2)) c2(.a(a), .y(y));
endmodule
"""
TOP = """module top;
  logic [7:0] a8, o8; logic [1:0] a2, o2, p2; logic [2:0] a3, o3;
  mid #(.W(8)) m8(.w(a8), .o(o8));
  mid #(.W(2)) m2(.w(a2), .o(o2));
  other x(.a(a2), .y(p2));
endmodule
"""
SPARE = """module spare #(parameter int S = 3)(input logic [S-1:0] a, output logic [S-1:0] y);
  assign y = a;
endmodule
"""
FILES = {"child.sv": CHILD, "mid.sv": MID, "other.sv": OTHER, "top.sv": TOP, "spare.sv": SPARE}


def edit_and_compare(tmp_path: Path, edits: dict[str, str], files: dict[str, str] | None = None) -> CombosResult:
    """Edit files after a first run, then run again; the stored rows must be those a fresh whole run stores."""
    paths = make(tmp_path / "work", files or FILES)
    store = AnalysisStore(tmp_path / "incremental.sqlite")
    run(store, paths)
    for name, text in edits.items():
        write(tmp_path / "work", name, text)
    result = run(store, paths)
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    assert run(fresh, paths).tier is ElaborationTier.WHOLE_SET
    assert rows(store) == rows(fresh)
    return result


def test_a_new_value_for_a_child_adds_its_combination_and_keeps_the_ones_other_callers_use(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, {"top.sv": TOP.replace("mid #(.W(2)) m2", "mid #(.W(3)) m2").replace("[1:0] a2, o2", "[2:0] a2, o2")})

    assert result.tier is ElaborationTier.SINGLE_FILE  # child keeps N=2 (other) and N=8, and gains N=3


def test_removing_an_instance_drops_the_combinations_nothing_else_uses(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, {"top.sv": TOP.replace("  mid #(.W(2)) m2(.w(a2), .o(o2));\n", "")})

    assert result.tier is ElaborationTier.SINGLE_FILE  # mid loses W=2; child keeps N=2 through `other`


def test_a_module_that_is_no_longer_instantiated_takes_the_whole_run(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, {"top.sv": TOP.replace("  mid #(.W(8)) m8(.w(a8), .o(o8));\n", "").replace("  mid #(.W(2)) m2(.w(a2), .o(o2));\n", "")})

    assert result.tier is ElaborationTier.WHOLE_SET  # `mid` becomes a top module of its own, with its default parameters


def test_a_condition_that_switches_an_instance_on_adds_the_instance_below(tmp_path: Path) -> None:
    before = MID.replace("  child #(.N(W)) u(.a(w), .y(o));\n", "  if (W > 4) begin : g\n    child #(.N(W)) u(.a(w), .y(o));\n  end else begin : h\n    assign o = w;\n  end\n")
    after = before.replace("W > 4", "W > 1")

    result = edit_and_compare(tmp_path, {"mid.sv": after}, {**FILES, "mid.sv": before})

    assert result.tier is ElaborationTier.SINGLE_FILE


def test_a_longer_generate_loop_adds_the_instances_of_each_iteration(tmp_path: Path) -> None:
    before = MID.replace(
        "  child #(.N(W)) u(.a(w), .y(o));\n",
        "  for (genvar i = 0; i < 2; i++) begin : g\n    child #(.N(W)) u(.a(w), .y());\n  end\n  assign o = w;\n",
    )
    after = before.replace("i < 2", "i < 3")

    result = edit_and_compare(tmp_path, {"mid.sv": after}, {**FILES, "mid.sv": before})

    assert result.tier is ElaborationTier.SINGLE_FILE


def test_a_module_that_nothing_instantiated_before_takes_the_whole_run(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, {"top.sv": TOP.replace("  other x", "  spare #(.S(5)) s(.a(a8[4:0]), .y());\n  other x")})

    assert result.tier is ElaborationTier.WHOLE_SET  # `spare` was a top module and no longer is


def test_two_instances_of_one_combination_are_both_updated(tmp_path: Path) -> None:
    before = TOP.replace("  mid #(.W(2)) m2(.w(a2), .o(o2));\n", "  mid #(.W(8)) m8b(.w(a8), .o());\n")
    after_mid = MID.replace("child #(.N(W)) u", "child #(.N(W + 1)) u").replace(".a(w), .y(o)", ".a({1'b0, w}), .y()")

    result = edit_and_compare(tmp_path, {"mid.sv": after_mid}, {**FILES, "top.sv": before})

    assert result.tier is ElaborationTier.SINGLE_FILE  # both `m8` and `m8b` have the new child below them


def test_a_parameter_that_becomes_width_affecting_takes_the_whole_run(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, {"mid.sv": MID.replace(".N(W)", ".N(W + K)")})

    assert result.tier is ElaborationTier.WHOLE_SET  # the stored combinations do not name K, so its value is not replayed


def test_a_module_instantiated_by_another_module_of_the_same_file_takes_the_whole_run(tmp_path: Path) -> None:
    both = MID + "module wrap #(parameter int V = 2)(input logic [V-1:0] a, output logic [V-1:0] y);\n  mid #(.W(V)) m(.w(a), .o(y));\nendmodule\n"
    top = TOP.replace("  other x", "  wrap #(.V(3)) wr(.a(a3), .y(o3));\n  other x")
    after = both.replace(".W(V)", ".W(V + 1)").replace("(.w(a), .o(y))", "(.w({1'b0, a}), .o())")

    result = edit_and_compare(tmp_path, {"mid.sv": after}, {**FILES, "mid.sv": both, "top.sv": top})

    assert result.tier is ElaborationTier.WHOLE_SET  # a changed module below a changed module: its instances are not the stored ones


@pytest.mark.parametrize("edit", ["a", "b"])
def test_the_edit_can_be_made_twice_in_a_row(tmp_path: Path, edit: str) -> None:
    paths = make(tmp_path / "work", FILES)
    store = AnalysisStore(tmp_path / "incremental.sqlite")
    run(store, paths)
    write(tmp_path / "work", "mid.sv", MID.replace(".N(W)", ".N(W + 1)").replace(".a(w), .y(o)", ".a({1'b0, w}), .y()"))
    assert run(store, paths).tier is ElaborationTier.SINGLE_FILE
    write(tmp_path / "work", "mid.sv", MID.replace(".N(W)", ".N(W + 2)" if edit == "a" else ".N(W)").replace(".a(w), .y(o)", ".a({2'b0, w}), .y()" if edit == "a" else ".a(w), .y(o)"))
    second = run(store, paths)
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    run(fresh, paths)

    assert second.tier is ElaborationTier.SINGLE_FILE
    assert rows(store) == rows(fresh)


def test_a_module_with_nothing_below_it_gains_a_child_under_one_of_two_equal_instances_takes_the_whole_run(tmp_path: Path) -> None:
    off = "  if (W > 100) begin : off\n    child #(.N(W)) z(.a(w), .y());\n  end\n  assign o = w;\n"
    bare = MID.replace("  child #(.N(W)) u(.a(w), .y(o));\n", off)
    after = bare.replace("  assign o = w;\n", "  child #(.N(W)) u(.a(w), .y());\n  assign o = w;\n")
    top = TOP.replace("  mid #(.W(2)) m2(.w(a2), .o(o2));\n", "  mid #(.W(8)) m8b(.w(a8), .o());\n")

    result = edit_and_compare(tmp_path, {"mid.sv": after}, {**FILES, "mid.sv": bare, "top.sv": top})

    assert result.tier is ElaborationTier.WHOLE_SET  # the record does not say which of `m8` and `m8b` the whole run enters


LEAF = """module leaf #(parameter int L = 2)(input logic [L-1:0] a, output logic [L-1:0] y);
  child #(.N(L)) cc(.a(a), .y(y));
endmodule
"""


def test_a_module_with_children_that_is_also_instantiated_elsewhere_takes_the_whole_run(tmp_path: Path) -> None:
    mid = MID.replace("  child #(.N(W)) u(.a(w), .y(o));\n", "  leaf #(.L(2)) lf(.a(w[1:0]), .y());\n  assign o = w;\n")
    other = OTHER.replace("  child #(.N(2)) c2(.a(a), .y(y));\n", "  leaf #(.L(2)) lf2(.a(a), .y(y));\n")
    files = {**FILES, "leaf.sv": LEAF, "mid.sv": mid, "other.sv": other}

    result = edit_and_compare(tmp_path, {"mid.sv": mid.replace("[1:0]), .y());", "[1:0]), .y());\n  assign o = ~w;")}, files)
    assert result.tier is ElaborationTier.SINGLE_FILE  # a body edit: nothing below changes

    result = edit_and_compare(tmp_path / "again", {"mid.sv": mid.replace("leaf #(.L(2)) lf", "leaf #(.L(2)) lf(.a(w[1:0]), .y());\n  leaf #(.L(2)) lg")}, files)
    assert result.tier is ElaborationTier.WHOLE_SET  # `leaf` has children and instances outside `mid`: which one the whole run enters is not known
