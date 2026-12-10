"""The single-file fast path with type parameters: a type that can be written back is replayed, any other takes the whole run."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis_store import AnalysisStore
from src.pkg.combos_cache import ElaborationTier
from tests.storage.test_combos_single_file import make, rows, run
from tests.support.width_site_helpers import write

TYPED = "module typed #(parameter type T = logic [7:0])(input T a, output logic [$bits(T)-1:0] c);\n  assign c = a;\nendmodule\n"
PACKAGE = "package pk; typedef struct packed {logic [3:0] hi; logic [3:0] lo;} pair_t; endpackage\n"


def edit_typed_and_compare(tmp_path: Path, files: dict[str, str]) -> ElaborationTier:
    """Store `files`, change the body of `typed.sv`, and require that the stored rows equal those of a fresh whole run."""
    paths = make(tmp_path / "work", files)
    store = AnalysisStore(tmp_path / "incremental.sqlite")
    run(store, paths)
    write(tmp_path / "work", "typed.sv", TYPED.replace("assign c = a;", "assign c = ~a;"))
    tier = run(store, paths).tier
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    run(fresh, paths)
    assert rows(store) == rows(fresh)
    return tier


def test_a_built_in_type_parameter_value_is_replayed(tmp_path: Path) -> None:
    top = "module top7; logic [7:0] a, c; typed #(.T(logic [7:0])) u(.a(a), .c(c)); endmodule\n"
    assert edit_typed_and_compare(tmp_path, {"typed.sv": TYPED, "top7.sv": top}) is ElaborationTier.SINGLE_FILE


def test_a_type_parameter_given_the_type_parameter_of_its_parent_is_replayed(tmp_path: Path) -> None:
    parent = "module parent #(parameter type D = logic [7:0])(input D a, output logic [7:0] c);\n  typed #(.T(D)) u(.a(a), .c(c));\nendmodule\n"
    top = "module top8; logic signed [7:0] a; logic [7:0] c; parent #(.D(logic signed [7:0])) p(.a(a), .c(c)); endmodule\n"
    files = {"typed.sv": TYPED, "parent.sv": parent, "top8.sv": top}
    assert edit_typed_and_compare(tmp_path, files) is ElaborationTier.SINGLE_FILE  # the stored value is `parent.D`, which no one can write back


def test_a_type_parameter_given_a_type_of_a_package_is_replayed(tmp_path: Path) -> None:
    top = "module top9; pk::pair_t a; logic [7:0] c; typed #(.T(pk::pair_t)) u(.a(a), .c(c)); endmodule\n"
    assert edit_typed_and_compare(tmp_path, {"pk.sv": PACKAGE, "typed.sv": TYPED, "top9.sv": top}) is ElaborationTier.SINGLE_FILE


def test_a_type_parameter_given_a_type_declared_inside_a_module_takes_the_whole_run(tmp_path: Path) -> None:
    top = "module top10; typedef struct packed {logic [3:0] hi; logic [3:0] lo;} loc_t; loc_t a; logic [7:0] c; typed #(.T(loc_t)) u(.a(a), .c(c)); endmodule\n"
    assert edit_typed_and_compare(tmp_path, {"typed.sv": TYPED, "top10.sv": top}) is ElaborationTier.WHOLE_SET  # no other module can name that type
