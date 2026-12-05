"""The list of parameters an instance may override travels with the module scope through every way a run builds the
symbol table: one process, several processes, and a file read back from the store."""
from __future__ import annotations

from src.run_lint import analyze
from tests.support.scratch import make_scratch

CHILD = "module child #(parameter int A = 1, parameter type T = logic, parameter int B = 3, localparam int L = 2, int C = 4) (); endmodule\n"
PARENT = "module parent; child #(10, logic, 20) u (); endmodule\n"
EXPECTED = ("A", "T", "B")


def test_the_overridable_parameters_of_a_module_survive_every_run_mode() -> None:
    root = make_scratch("_tmp_overridable_parameters", "round_trip")
    child, parent, store = root / "child.sv", root / "parent.sv", root / "store.sqlite"
    child.write_text(CHILD, encoding="utf-8")
    parent.write_text(PARENT, encoding="utf-8")
    paths = [child, parent]

    runs = {
        "one process": analyze(paths, jobs=1, use_cache=False),
        "several processes": analyze(paths, jobs=2, use_cache=False),
        "store, cold": analyze(paths, jobs=2, store_path=store),
        "store, warm": analyze(paths, jobs=2, store_path=store),
    }

    assert runs["store, warm"].cache_stats == {"hits": 2, "misses": 0}
    for name, result in runs.items():
        assert result.symbol_table.modules["child"][0].overridable_parameters == EXPECTED, name
        assert result.symbol_table.modules["parent"][0].overridable_parameters == (), name
