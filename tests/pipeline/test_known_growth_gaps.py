"""Shape tests for known superlinear and repeated-work gaps, marked as strict expected failures until fixed.

Each test asserts the shape the pass should have after its fix. Strict xfail turns an unexpected pass into a failure so
the marker is removed in the commit that lands the fix.
"""
from __future__ import annotations

from pathlib import Path

import pytest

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


@pytest.mark.xfail(
    strict=True,
    reason="instantiation lookup scans every instantiation in the table once per module",
)
def test_instantiations_are_not_scanned_for_each_module_in_one_file(tmp_path: Path) -> None:
    # reading instantiations must grow linearly with module and instance count, not as modules times instantiations
    names = ["fields_mapping.py:get"]
    four, eight, sixteen = (
        _cold_counts(tmp_path / f"n{n}", {"design.sv": modules_in_one_file(n)}, names) for n in (4, 8, 16)
    )
    c4, c8, c16 = (four[names[0]], eight[names[0]], sixteen[names[0]])

    assert c16 - c8 == 2 * (c8 - c4), (c4, c8, c16)


@pytest.mark.xfail(
    strict=True,
    reason="instantiation lookup scans every instantiation in the table once per module",
)
def test_instantiations_are_not_scanned_for_each_module_in_a_chain(tmp_path: Path) -> None:
    # in a chain of `n` modules and `n - 1` instantiations, instantiation reads must grow linearly with chain depth
    names = ["fields_mapping.py:get"]
    four, eight, sixteen = (
        _cold_counts(tmp_path / f"n{n}", {"chain.sv": module_chain(n)}, names) for n in (4, 8, 16)
    )
    c4, c8, c16 = (four[names[0]], eight[names[0]], sixteen[names[0]])

    assert c16 - c8 == 2 * (c8 - c4), (c4, c8, c16)
