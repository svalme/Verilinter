"""Tier 2, option 2: an edit of a port, a parameter list or a default is replayed from the callers of the changed module, and
the stored rows are the rows a whole run stores. Each case edits one file after a first run and compares every stored row with a
fresh whole run; a case that cannot be replayed must take the whole run."""
from __future__ import annotations

from pathlib import Path

from src.pkg.combos.cache import ElaborationTier
from tests.storage.test_combos_structure import CHILD, FILES as BASE, MID, OTHER, TOP, edit_and_compare

# the replay compiles the callers and what they instantiate; unrelated modules keep that below the share of the set that pays
PAD = "module pad{0} #(parameter int Q = {1})(input logic [Q-1:0] a);" + chr(10) + "endmodule" + chr(10)
FILES = {**BASE, **{f"pad{n}.sv": PAD.format(n, n + 2) for n in range(6)}}


def test_a_wider_port_changes_the_widths_the_callers_connect(tmp_path: Path) -> None:
    child = CHILD.replace("output logic [N-1:0] y", "output logic [N:0] y")

    result = edit_and_compare(tmp_path, {"child.sv": child}, FILES)

    assert result.tier is ElaborationTier.SINGLE_FILE


def test_a_new_parameter_with_a_default_reaches_the_callers_that_leave_it(tmp_path: Path) -> None:
    child = CHILD.replace("parameter int N = 4", "parameter int N = 4, parameter int M = 2").replace("assign y = a;", "assign y = a + M;")

    result = edit_and_compare(tmp_path, {"child.sv": child}, FILES)

    assert result.tier is ElaborationTier.SINGLE_FILE


def test_a_changed_default_moves_the_caller_that_leaves_it_and_not_the_ones_that_write_it(tmp_path: Path) -> None:
    top = TOP.replace("  other x(", "  logic [3:0] a4, o4;\n  child c3(.a(a4), .y(o4));\n  other x(")
    files = {**FILES, "top.sv": top}

    result = edit_and_compare(tmp_path, {"child.sv": CHILD.replace("N = 4", "N = 5")}, files)

    assert result.tier is ElaborationTier.SINGLE_FILE  # `c3` takes the default; `mid` and `other` write N


def test_the_default_of_a_module_that_one_caller_overrides_and_another_does_not(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, {"mid.sv": MID.replace("parameter int W = 8", "parameter int W = 2")}, FILES)

    assert result.tier is ElaborationTier.SINGLE_FILE  # `m8` writes W, `m2` writes W: the same here; the callers decide


def test_a_top_module_with_a_new_default_is_replayed_itself(tmp_path: Path) -> None:
    files = {**FILES, "top.sv": TOP.replace("module top;", "module top #(parameter int T = 2);").replace("[1:0] a2", "[T-1:0] a2")}
    edited = files["top.sv"].replace("T = 2", "T = 3")

    result = edit_and_compare(tmp_path, {"top.sv": edited}, files)

    assert result.tier is ElaborationTier.SINGLE_FILE


def test_a_module_with_two_callers_is_replayed_from_both(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, {"child.sv": CHILD.replace("input logic [N-1:0] a", "input logic [N:0] a")}, FILES)

    assert result.tier is ElaborationTier.SINGLE_FILE  # `mid` and `other` both instantiate `child`


def test_a_port_added_to_a_module_below_two_levels_reaches_the_modules_above(tmp_path: Path) -> None:
    child = CHILD.replace("output logic [N-1:0] y", "output logic [N-1:0] y, input logic [N-1:0] extra = '0")
    result = edit_and_compare(tmp_path, {"child.sv": child}, FILES)

    assert result.tier is ElaborationTier.SINGLE_FILE


def test_a_parent_with_a_parameter_its_combination_lacks_is_replayed_when_no_name_goes_up(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, {"child.sv": CHILD.replace("output logic [N-1:0] y", "output logic [N:0] y")}, FILES)

    assert result.tier is ElaborationTier.SINGLE_FILE  # `mid` has `K`, which reaches no width


def test_a_name_that_goes_up_into_a_parent_with_a_parameter_its_combination_lacks_takes_the_whole_run(tmp_path: Path) -> None:
    child = CHILD.replace("assign y = a;", "assign y = a + top.m8.K;")
    files = {**FILES, "child.sv": child}

    result = edit_and_compare(tmp_path, {"child.sv": child.replace("output logic [N-1:0] y", "output logic [N:0] y")}, files)

    assert result.tier is ElaborationTier.WHOLE_SET


def test_an_interface_edit_in_a_small_set_is_elaborated_whole_when_the_callers_are_most_of_it(tmp_path: Path) -> None:
    result = edit_and_compare(tmp_path, {"child.sv": CHILD.replace("N = 4", "N = 5")}, BASE)

    assert result.tier is ElaborationTier.WHOLE_SET  # the callers and what is below them are three of the five files


def test_a_module_that_only_an_off_generate_branch_instantiates_changes_nothing_when_its_port_does(tmp_path: Path) -> None:
    dead = "module dead #(parameter int D = 2)(input logic [D-1:0] a);" + chr(10) + "endmodule" + chr(10)
    mid = MID.replace("  child #(.N(W))", "  if (W > 100) begin : off" + chr(10) + "    dead #(.D(W)) d(.a(w));" + chr(10) + "  end" + chr(10) + "  child #(.N(W))")
    files = {**FILES, "mid.sv": mid, "dead.sv": dead}

    result = edit_and_compare(tmp_path, {"dead.sv": dead.replace("input logic [D-1:0] a", "input logic [D:0] a")}, files)

    assert result.tier is ElaborationTier.SINGLE_FILE


def test_a_module_whose_parameter_type_is_written_out_takes_the_whole_run(tmp_path: Path) -> None:
    text = "module wide #(parameter type T = struct packed {logic p; logic [3:0] q;})(output T y);" + chr(10) + "endmodule" + chr(10)
    files = {**FILES, "wide.sv": text}

    result = edit_and_compare(tmp_path, {"wide.sv": text.replace("output T y", "output T y, input logic z")}, files)

    assert result.tier is ElaborationTier.WHOLE_SET  # the compilation names the type, so the replay and the whole run name it differently
