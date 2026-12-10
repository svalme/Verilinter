"""A changed module that names something outside its instance is replayed below an enclosing instance, and what is stored
is what a whole run stores."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.analysis_store import AnalysisStore
from src.pkg.combos_cache import CombosResult, ElaborationTier
from tests.support.pass_counting import count_calls
from tests.storage.test_combos_single_file import CHILD, FILES, MID, make, rows, run, write

FILLERS = {f"unrelated{n}.sv": f"module unrelated{n}(input logic a, output logic b);\n  assign b = a;\nendmodule\n" for n in range(8)}


def edit_and_compare(tmp_path: Path, name: str, new_text: str, files: dict[str, str] | None = None) -> CombosResult:
    """Edit one file after a first run and run again; the stored rows must be those of a fresh whole run."""
    base = {**(files or FILES), **FILLERS}
    paths = make(tmp_path / "work", base)
    store = AnalysisStore(tmp_path / "incremental.sqlite")
    run(store, paths)
    write(tmp_path / "work", name, new_text)
    result = run(store, paths)
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    assert run(fresh, paths).tier is ElaborationTier.WHOLE_SET
    assert rows(store) == rows(fresh)
    return result


def test_a_name_that_goes_up_by_module_name_is_replayed_below_that_module(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, "mid.sv", MID.replace("assign o = k;", "assign o = top.c8;"))
    assert result.tier is ElaborationTier.SINGLE_FILE


def test_a_name_that_goes_up_by_instance_name_is_replayed_below_that_instance(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, "child.sv", CHILD.replace("assign c = a;", "assign c = m8.k;"))
    assert result.tier is ElaborationTier.SINGLE_FILE  # `child` is below `m8` in one instance and below `m2` in the other


def test_a_name_that_goes_to_a_sibling_is_replayed_below_the_instance_that_holds_both(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, "mid.sv", MID.replace("assign o = k;", "assign o = top.c2;"))
    assert result.tier is ElaborationTier.SINGLE_FILE


def test_a_name_that_goes_up_two_levels_is_replayed_two_levels_up(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, "child.sv", CHILD.replace("assign c = a;", "assign c = top.c8;"))
    assert result.tier is ElaborationTier.SINGLE_FILE


def test_a_statement_that_records_nothing_but_names_a_parent_still_promotes(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, "child.sv", CHILD.replace("assign c = a;", 'assign c = a;\n  initial $display("%d", top.c8);'))
    assert result.tier is ElaborationTier.SINGLE_FILE


def test_a_promoted_compile_that_would_cover_most_of_the_set_takes_the_whole_run(tmp_path: Path) -> None:
    paths = make(tmp_path / "work")  # three files: every one is below `top`
    store = AnalysisStore(tmp_path / "s.sqlite")
    run(store, paths)
    write(tmp_path / "work", "mid.sv", MID.replace("assign o = k;", "assign o = top.c8;"))

    assert run(store, paths).tier is ElaborationTier.WHOLE_SET


LEAF = "module leaf #(parameter int W = 8)(output logic [W-1:0] o);\n  assign o = '0;\nendmodule\n"
LEAF_NAMES_ITS_CONTEXT = LEAF.replace("assign o = '0;", "assign o = u_ctx.s;")


def two_contexts(width_b: int) -> dict[str, str]:
    """`leaf` with the same parameters under two modules, each instantiated as `u_ctx` and each with a signal `s`."""
    return {
        "leaf.sv": LEAF,
        "ctx_a.sv": "module ctx_a;\n  logic [3:0] s;\n  leaf #(.W(8)) l();\nendmodule\n",
        "ctx_b.sv": f"module ctx_b;\n  logic [{width_b - 1}:0] s;\n  leaf #(.W(8)) l();\nendmodule\n",
        "top_a.sv": "module top_a;\n  ctx_a u_ctx();\nendmodule\n",
        "top_b.sv": "module top_b;\n  ctx_b u_ctx();\nendmodule\n",
    }


def test_a_module_that_has_other_widths_with_the_same_parameters_under_two_ancestors_takes_the_whole_run(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, "leaf.sv", LEAF_NAMES_ITS_CONTEXT, two_contexts(2))
    assert result.tier is ElaborationTier.WHOLE_SET  # one record cannot hold a 4-bit and a 2-bit `u_ctx.s`


def test_a_module_that_has_the_same_widths_under_two_ancestors_is_replayed(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, "leaf.sv", LEAF_NAMES_ITS_CONTEXT, two_contexts(4))
    assert result.tier is ElaborationTier.SINGLE_FILE


def test_an_ancestor_with_a_parameter_the_record_does_not_hold_takes_the_whole_run(tmp_path: Path) -> None:
    files = dict(FILES)
    files["top.sv"] = FILES["top.sv"].replace("module top;", "module top #(parameter int UNUSED = 3);")
    result = edit_and_compare(tmp_path, "mid.sv", MID.replace("assign o = k;", "assign o = top.c8;"), files)
    assert result.tier is ElaborationTier.WHOLE_SET  # a name that goes up may read `UNUSED`, which the record does not give


def _many_instances(count: int) -> dict[str, str]:
    instances = "".join(f"  mid #(.W(8)) m{n}(.w(a8), .o(c8));\n" for n in range(count))
    top = f"module top;\n  logic [7:0] a8; logic [3:0] c8;\n{instances}endmodule\n"
    return {**FILES, "top.sv": top}


def _shadow_reads(tmp_path: Path, count: int) -> int:
    files = {**_many_instances(count), **FILLERS}
    paths = make(tmp_path / f"work{count}", files)
    store = AnalysisStore(tmp_path / f"s{count}.sqlite")
    run(store, paths)
    write(tmp_path / f"work{count}", "mid.sv", MID.replace("assign o = k;", "assign o = top.c8;"))
    counts = count_calls(lambda: run(store, paths), ["combo_recorder.py:begin_shadow"])
    return counts["combo_recorder.py:begin_shadow"]


def test_the_comparison_of_instances_grows_with_the_instances_of_the_changed_module_and_no_faster(tmp_path: Path) -> None:
    few, many = _shadow_reads(tmp_path, 8), _shadow_reads(tmp_path, 32)

    assert few == 7 and many == 31  # one read for each instance after the first of the same module and parameters
