"""How the work of collecting the signal names wired to instances grows with the number of modules.

The names are collected in one pass over the instantiations, and each module looks its own up. They must not be collected
again for each module, which would read every instantiation once per module."""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from tests.support.designs import (
    module_chain,
    modules_in_one_file,
)
from tests.support.pass_counting import count_calls


def _write(root: Path, files: dict[str, str]) -> dict[str, Path]:
    root.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}
    for name, text in files.items():
        path = root / name
        path.write_bytes(text.encode("utf-8"))
        written[name] = path
    return written


def _cold_counts(root: Path, files: dict[str, str], names: list[str]) -> dict[str, int]:
    paths = list(_write(root, files).values())
    return count_calls(lambda: analyze(paths, jobs=1, use_cache=False), names)


_CONNECTED_NAMES = "connection_analysis.py:signal_names_connected_to_instances"


def test_instantiations_are_not_scanned_for_each_module_in_one_file(tmp_path: Path) -> None:
    # the signal names wired to instances are collected in one pass over the instantiations, whatever the module count
    four, eight, sixteen = (
        _cold_counts(tmp_path / f"n{n}", {"design.sv": modules_in_one_file(n)}, [_CONNECTED_NAMES]) for n in (4, 8, 16)
    )
    c4, c8, c16 = (four[_CONNECTED_NAMES], eight[_CONNECTED_NAMES], sixteen[_CONNECTED_NAMES])

    assert c4 >= 1, "the rule that reads the names did not run"
    assert c4 == c8 == c16, (c4, c8, c16)


def test_instantiations_are_not_scanned_for_each_module_in_a_chain(tmp_path: Path) -> None:
    # in a chain of `n` modules the instantiations are still read in one pass, not once per module
    four, eight, sixteen = (
        _cold_counts(tmp_path / f"n{n}", {"chain.sv": module_chain(n)}, [_CONNECTED_NAMES]) for n in (4, 8, 16)
    )
    c4, c8, c16 = (four[_CONNECTED_NAMES], eight[_CONNECTED_NAMES], sixteen[_CONNECTED_NAMES])

    assert c4 >= 1, "the rule that reads the names did not run"
    assert c4 == c8 == c16, (c4, c8, c16)
