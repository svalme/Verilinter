"""The single-file fast path: it applies to a body edit only, and its result is what the whole-run path gives."""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from src.pkg.analysis_store import AnalysisStore
from src.pkg.combos_cache import CombosResult, ElaborationTier, combos_for_set
from src.pkg.rules.width_and_signedness.combination_facts import wanted_of
from tests.support.width_site_helpers import sites_of, write

CHILD = """module child #(parameter int N = 4, parameter int M = 2)(input logic [N-1:0] a, output logic [3:0] c);
  logic [M-1:0] t;
  assign c = a;
  always_comb t = a;
endmodule
"""
MID = """module mid #(parameter int W = 8)(input logic [W-1:0] w, output logic [3:0] o);
  logic [3:0] k;
  child #(.N(W)) u(.a(w), .c(k));
  generate if (W > 4) begin : wide
    assign o = k;
  end else begin : narrow
    assign o = k + 1;
  end endgenerate
endmodule
"""
TOP = """module top;
  logic [7:0] a8; logic [3:0] c8, c2; logic [1:0] a2;
  mid #(.W(8)) m8(.w(a8), .o(c8));
  mid #(.W(2)) m2(.w({6'b0, a2}), .o(c2));
endmodule
"""
FILES = {"child.sv": CHILD, "mid.sv": MID, "top.sv": TOP}


def make(folder: Path, files: dict[str, str] | None = None) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    return [write(folder, name, text) for name, text in (files or FILES).items()]


def run(store: AnalysisStore | None, paths: list[Path], defines: list[str] | None = None) -> CombosResult:
    hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    sites = [site for path in paths for site in sites_of(path)]
    return combos_for_set(store, paths, hashes, [], None, defines, wanted_of(sites))


def rows(store: AnalysisStore) -> dict[str, tuple[str, str, dict]]:
    found = store.load_elaboration_slices(set_id=only_set(store))
    return {Path(path).name: (item.file_hash, item.slice_hash, item.payload) for path, item in found.items()}


def only_set(store: AnalysisStore) -> str:
    conn = store.connection.connect()
    try:
        (row,) = conn.execute("SELECT set_id FROM cached_elaboration_sets").fetchall()
    finally:
        conn.close()
    return row["set_id"]


def edit_and_compare(tmp_path: Path, name: str, new_text: str) -> CombosResult:
    """Edit one file after a first run, then run again; the stored rows must be those a fresh whole run stores."""
    paths = make(tmp_path / "work")
    store = AnalysisStore(tmp_path / "incremental.sqlite")
    run(store, paths)
    write(tmp_path / "work", name, new_text)
    result = run(store, paths)
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    expected = run(fresh, paths)
    assert expected.tier is ElaborationTier.WHOLE_SET
    assert rows(store) == rows(fresh)
    return result


def test_a_body_edit_compiles_the_changed_file_and_stores_what_a_whole_run_stores(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, "mid.sv", MID.replace("assign o = k;", "assign o = k ^ k;"))
    assert result.tier is ElaborationTier.SINGLE_FILE
    assert result.files_compiled < 3 and result.rows_written == 1


def test_an_edit_in_a_leaf_module_that_other_files_instantiate_keeps_its_combinations(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, "child.sv", CHILD.replace("always_comb t = a;", "always_comb t = a + 1;"))
    assert result.tier is ElaborationTier.SINGLE_FILE


def test_an_edit_in_the_top_module_is_a_body_edit(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, "top.sv", TOP.replace("logic [3:0] c8, c2;", "logic [3:0] c8, c2, extra;"))
    assert result.tier is ElaborationTier.SINGLE_FILE


@pytest.mark.parametrize(
    ("name", "old", "new", "why"),
    [
        ("child.sv", "parameter int N = 4", "parameter int N = 5", "a parameter default changed: the record does not say which instances took it"),
        ("child.sv", "output logic [3:0] c", "output logic [3:0] c, output logic extra", "a port was added: the callers' connections change"),
        ("child.sv", "input logic [N-1:0] a", "input logic [N:0] a", "a port width changed"),
    ],
)
def test_an_edit_to_a_header_is_elaborated_whole(tmp_path: Path, name: str, old: str, new: str, why: str) -> None:
    result = edit_and_compare(tmp_path, name, FILES[name].replace(old, new))
    assert result.tier is ElaborationTier.WHOLE_SET, why


@pytest.mark.parametrize(
    ("name", "old", "new", "why"),
    [
        ("mid.sv", ".N(W)", ".N(W + 1)", "the value a child receives changed"),
        ("mid.sv", "W > 4", "W > 5", "a generate condition changed"),
        ("top.sv", "mid #(.W(2)) m2", "mid #(.W(3)) m2", "an override changed"),
        ("top.sv", "endmodule", "mid #(.W(4)) m4(.w(4'b0), .o()); endmodule", "an instance was added"),
        ("mid.sv", "logic [3:0] k;", "function automatic int f(); return 1; endfunction logic [3:0] k;", "a function was added"),
    ],
)
def test_an_edit_to_the_structure_of_a_module_is_replayed_with_the_modules_below_it(tmp_path: Path, name: str, old: str, new: str, why: str) -> None:
    result = edit_and_compare(tmp_path, name, FILES[name].replace(old, new))
    assert result.tier is ElaborationTier.SINGLE_FILE, why


def test_a_changed_package_is_elaborated_whole(tmp_path: Path) -> None:
    files = {"pkg.sv": "package p; localparam int X = 3; endpackage\n", **FILES}
    paths = make(tmp_path / "work", files)
    store = AnalysisStore(tmp_path / "s.sqlite")
    run(store, paths)
    write(tmp_path / "work", "pkg.sv", "package p; localparam int X = 4; endpackage\n")
    assert run(store, paths).tier is ElaborationTier.WHOLE_SET


def test_a_changed_define_or_a_new_file_is_elaborated_whole(tmp_path: Path) -> None:
    paths = make(tmp_path / "work")
    store = AnalysisStore(tmp_path / "s.sqlite")
    run(store, paths)
    assert run(store, paths, defines=["X=1"]).tier is ElaborationTier.WHOLE_SET
    extra = write(tmp_path / "work", "extra.sv", "module extra; endmodule\n")
    assert run(store, [*paths, extra]).tier is ElaborationTier.WHOLE_SET


def test_two_body_edits_in_one_run_are_both_applied(tmp_path: Path) -> None:
    paths = make(tmp_path / "work")
    store = AnalysisStore(tmp_path / "incremental.sqlite")
    run(store, paths)
    write(tmp_path / "work", "child.sv", CHILD.replace("always_comb t = a;", "always_comb t = ~a;"))
    write(tmp_path / "work", "mid.sv", MID.replace("assign o = k;", "assign o = ~k;"))
    result = run(store, paths)
    assert result.tier is ElaborationTier.SINGLE_FILE
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    run(fresh, paths)
    assert rows(store) == rows(fresh)


def test_a_name_that_goes_down_into_a_child_is_replayed(tmp_path: Path) -> None:
    text = MID.replace("assign o = k;", "assign o = u.t[0] ? k : 4'd0;")
    paths = make(tmp_path / "work")
    store = AnalysisStore(tmp_path / "s.sqlite")
    run(store, paths)
    write(tmp_path / "work", "mid.sv", text)
    assert run(store, paths).tier is ElaborationTier.SINGLE_FILE  # `u.t` is a signal of a child, whose size the pinned parameters give
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    run(fresh, paths)
    assert rows(store) == rows(fresh)


def test_a_type_from_a_package_that_no_file_declares_does_not_stop_the_fast_path(tmp_path: Path) -> None:
    mod = "module ext #(parameter int W = 4)(input absent_pkg::cfg_t cfg, output logic [W-1:0] c);\n  assign c = '0;\nendmodule\n"
    top = "module top11; logic [5:0] c; ext #(.W(6)) u(.cfg('0), .c(c)); endmodule\n"
    paths = make(tmp_path / "work", {"ext.sv": mod, "top11.sv": top})
    store = AnalysisStore(tmp_path / "s.sqlite")
    run(store, paths)
    write(tmp_path / "work", "ext.sv", mod.replace("'0;", "'1;"))
    assert run(store, paths).tier is ElaborationTier.SINGLE_FILE  # the whole run reports the same missing package
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    run(fresh, paths)
    assert rows(store) == rows(fresh)


def test_a_name_that_goes_up_to_an_enclosing_module_takes_the_whole_run(tmp_path: Path) -> None:
    text = MID.replace("assign o = k;", "assign o = top.c8;")
    paths = make(tmp_path / "work")
    store = AnalysisStore(tmp_path / "s.sqlite")
    run(store, paths)
    write(tmp_path / "work", "mid.sv", text)
    assert run(store, paths).tier is ElaborationTier.WHOLE_SET  # the value depends on the instance around `mid`
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    run(fresh, paths)
    assert rows(store) == rows(fresh)


def test_a_parameter_without_a_declared_type_keeps_the_type_of_the_value_it_was_given(tmp_path: Path) -> None:
    mod = "module flag #(parameter X = 1)(output logic [3:0] c);\n  assign c = {X, 3'b0};\nendmodule\n"
    top = "module top4; logic [3:0] c; flag #(.X(1'b1)) u(.c(c)); endmodule\n"
    paths = make(tmp_path / "work", {"flag.sv": mod, "top4.sv": top})
    store = AnalysisStore(tmp_path / "incremental.sqlite")
    run(store, paths)
    write(tmp_path / "work", "flag.sv", mod.replace("3'b0", "3'b1"))
    result = run(store, paths)  # the value `1'b1` makes X one bit wide: a replay that converted it to an integer would not
    assert result.tier is ElaborationTier.SINGLE_FILE
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    run(fresh, paths)
    assert rows(store) == rows(fresh)


def test_a_module_instantiated_only_in_a_generate_branch_that_is_off_is_still_compiled(tmp_path: Path) -> None:
    unused = "module gx;\nendmodule\n"
    mod = "module mx #(parameter ON = 0)(input logic a);\n  if (ON) begin : b\n    gx u();\n  end\n  logic [3:0] t;\n  always_comb t = {3'b0, a};\nendmodule\n"
    root = "module rx;\n  mx u(.a(1'b0));\nendmodule\n"
    paths = make(tmp_path / "work", {"gx.sv": unused, "mx.sv": mod, "rx.sv": root})
    store = AnalysisStore(tmp_path / "incremental.sqlite")
    run(store, paths)
    write(tmp_path / "work", "mx.sv", mod.replace("3'b0", "3'b1"))
    result = run(store, paths)  # `gx` was never elaborated, so it has no stored combination, but its parameters flow from `mx`
    assert result.tier is ElaborationTier.SINGLE_FILE
    assert result.files_compiled == 2


def test_a_module_with_an_enum_parameter_named_by_package_is_replayed(tmp_path: Path) -> None:
    pkg = "package pk; typedef enum int {RA, RB} mode_e; endpackage\n"
    mod = "module en #(parameter pk::mode_e MODE = pk::RA, parameter int W = 4)(output logic [W-1:0] c);\n  assign c = MODE == pk::RB ? '1 : '0;\nendmodule\n"
    top = "module top5; logic [5:0] c; en #(.MODE(pk::RB), .W(6)) u(.c(c)); endmodule\n"
    paths = make(tmp_path / "work", {"pk.sv": pkg, "en.sv": mod, "top5.sv": top})
    store = AnalysisStore(tmp_path / "incremental.sqlite")
    run(store, paths)
    write(tmp_path / "work", "en.sv", mod.replace("'1 : '0", "'0 : '1"))
    result = run(store, paths)  # the stored value is the number `1`, given back as a cast to the parameter's named type
    assert result.tier is ElaborationTier.SINGLE_FILE
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    run(fresh, paths)
    assert rows(store) == rows(fresh)


def test_a_module_with_an_enum_parameter_named_through_an_import_is_replayed(tmp_path: Path) -> None:
    pkg = "package pk; typedef enum int {RA, RB} mode_e; endpackage\n"
    mod = "module en import pk::*; #(parameter mode_e MODE = RA, parameter int W = 4)(output logic [W-1:0] c);\n  assign c = MODE == RB ? '1 : '0;\nendmodule\n"
    top = "module top3; logic [5:0] c; en #(.MODE(pk::RB), .W(6)) u(.c(c)); endmodule\n"
    paths = make(tmp_path / "work", {"pk.sv": pkg, "en.sv": mod, "top3.sv": top})
    store = AnalysisStore(tmp_path / "incremental.sqlite")
    run(store, paths)
    write(tmp_path / "work", "en.sv", mod.replace("'1 : '0", "'0 : '1"))
    result = run(store, paths)  # the type is named through the module's own import, which the generated top repeats
    assert result.tier is ElaborationTier.SINGLE_FILE
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    run(fresh, paths)
    assert rows(store) == rows(fresh)
