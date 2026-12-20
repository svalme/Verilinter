"""The formal of each call argument is stored with the combinations and replayed with them.

`run` of `test_combos_single_file.py` asks for the formals of every call argument a site names, so each replay compares them with
a fresh whole run. These cases pin that the rows do hold the formals, that a formal that depends on a parameter is stored with the
width of each instance, and that a body edit that changes a call's formal moves the stored width."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis_store import AnalysisStore
from src.pkg.combos.cache import ElaborationTier
from tests.storage.test_combos_single_file import MID, TOP, make, rows, run, write

CHILD = """module child #(parameter int N = 4)(input logic [N-1:0] a, output logic [3:0] c);
  function automatic logic [3:0] low(input logic [N-1:0] x);
    return x[3:0];
  endfunction
  assign c = low(a);
endmodule
"""
FILES = {"child.sv": CHILD, "mid.sv": MID, "top.sv": TOP}


def _formal_widths(store: AnalysisStore, module: str) -> set[tuple[str, int]]:
    """The (formal, width) pairs stored for the call arguments held by `module`."""
    found = set()
    for _file_hash, _slice_hash, payload in rows(store).values():
        for item in payload["modules"]:
            if item["module"][0] != module:
                continue
            for combo in item["combos"]:
                for actuals in combo.get("arguments", {}).values():
                    for *_key, _is_name, binding in actuals:
                        found.add((binding[0], binding[2]))
    return found


def test_the_rows_of_a_first_run_hold_the_formal_of_each_argument(tmp_path: Path) -> None:
    store = AnalysisStore(tmp_path / "s.sqlite")
    run(store, make(tmp_path / "work", FILES))
    assert _formal_widths(store, "child") == {("x", 8), ("x", 2)}  # `child` is held with N = 8 and N = 2


def test_a_wider_formal_is_stored_with_its_new_width_after_a_body_edit(tmp_path: Path) -> None:
    paths = make(tmp_path / "work", FILES)
    store = AnalysisStore(tmp_path / "incremental.sqlite")
    run(store, paths)
    write(tmp_path / "work", "child.sv", CHILD.replace("input logic [N-1:0] x", "input logic [N:0] x"))
    result = run(store, paths)
    assert result.tier in (ElaborationTier.SINGLE_FILE, ElaborationTier.WHOLE_SET)
    fresh = AnalysisStore(tmp_path / "fresh.sqlite")
    run(fresh, paths)
    assert rows(store) == rows(fresh)
    assert _formal_widths(store, "child") == {("x", 9), ("x", 3)}
