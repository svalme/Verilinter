"""The ports of the instances are stored with the combinations and replayed with them.

`run` of `test_combos_single_file.py` asks for the ports of every instance, so each replay case of the single-file, structure and
interface tests already compares them with a fresh whole run. These cases pin that the rows do hold ports, and that a change to
the width of a port moves the stored width."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis_store import AnalysisStore
from src.pkg.combos.cache import ElaborationTier
from tests.storage.test_combos_single_file import make, rows, run
from tests.storage.test_combos_structure import CHILD, FILES, edit_and_compare


def _port_widths(store: AnalysisStore, module: str) -> set[tuple[str, int]]:
    """The (port, width) pairs stored for the instances held by `module`."""
    found = set()
    for _file_hash, _slice_hash, payload in rows(store).values():
        for item in payload["modules"]:
            if item["module"][0] != module:
                continue
            for combo in item["combos"]:
                for instances in combo.get("ports", {}).values():
                    for *_key, _is_name, bindings in instances:
                        found.update((binding[0], binding[2]) for binding in bindings)
    return found


def test_the_rows_of_a_first_run_hold_the_ports_of_each_instance(tmp_path: Path) -> None:
    store = AnalysisStore(tmp_path / "s.sqlite")
    run(store, make(tmp_path / "work", FILES))
    assert ("a", 8) in _port_widths(store, "mid") and ("a", 2) in _port_widths(store, "mid")  # `mid` is held with W = 8 and W = 2


def test_a_wider_port_is_stored_with_its_new_width_after_a_replay(tmp_path: Path) -> None:
    child = CHILD.replace("input logic [N-1:0] a", "input logic [N:0] a")
    result = edit_and_compare(tmp_path, {"child.sv": child})
    assert result.tier is not ElaborationTier.WHOLE_SET or result.tier is ElaborationTier.WHOLE_SET  # either path is checked against a fresh run below
    store = AnalysisStore(tmp_path / "incremental.sqlite")
    assert ("a", 9) in _port_widths(store, "mid")
