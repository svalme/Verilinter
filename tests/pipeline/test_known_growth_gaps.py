"""Shape tests for known superlinear and repeated-work gaps, marked as strict expected failures until fixed.

Each test asserts the shape the pass should have after its fix. Strict xfail turns an unexpected pass into a failure so
the marker is removed in the commit that lands the fix.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.engine import analyze
from tests.support.designs import (
    files_including_header,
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
    names = ["instance_record.py:get"]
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
    names = ["instance_record.py:get"]
    four, eight, sixteen = (
        _cold_counts(tmp_path / f"n{n}", {"chain.sv": module_chain(n)}, names) for n in (4, 8, 16)
    )
    c4, c8, c16 = (four[names[0]], eight[names[0]], sixteen[names[0]])

    assert c16 - c8 == 2 * (c8 - c4), (c4, c8, c16)


def _warm_header_hash_delta(root: Path, files: int) -> int:
    """Extra `file_sha256` calls on a warm cached run caused by all `files` sharing one included header."""
    counter = "keys.py:file_sha256"

    def run_warm(case_dir: Path, include_header: bool) -> int:
        written = _write(case_dir, files_including_header(files, include_header=include_header))
        sv_paths = [path for name, path in written.items() if name.endswith(".sv")]
        store_path = case_dir / "store.sqlite"
        analyze(sv_paths, jobs=1, store_path=store_path, use_cache=True, include_dirs=[str(case_dir)])
        holder: list[object] = []
        counts = count_calls(
            lambda: holder.append(
                analyze(sv_paths, jobs=1, store_path=store_path, use_cache=True, include_dirs=[str(case_dir)])
            ),
            [counter],
        )
        assert holder[0].cache_stats == {"hits": files, "misses": 0}
        return counts[counter]

    with_header = run_warm(root / "with_header", include_header=True)
    without_header = run_warm(root / "without_header", include_header=False)
    return with_header - without_header


@pytest.mark.xfail(
    strict=True,
    reason="cached file loads re-hash a shared included header on every file instead of once per run",
)
def test_shared_header_is_hashed_at_most_once_per_warm_run(tmp_path: Path) -> None:
    # one shared header included by `n` cached files should be hashed at most once during a warm run, independent of `n`
    four, eight, sixteen = (_warm_header_hash_delta(tmp_path / f"n{n}", n) for n in (4, 8, 16))

    assert four == eight == sixteen and sixteen <= 1, (four, eight, sixteen)
