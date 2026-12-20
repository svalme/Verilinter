"""How often source files and shared included headers are hashed during one analysis run.

Each source file and each unique included header must be hashed at most once per run—both on a cold run (pre-scans,
worker header dependency capture, cache lookup and store) and on a warm cached run (pre-scan and worker cache loads).
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from tests.support.designs import files_including_header
from tests.support.pass_counting import count_calls

HASH_COUNTER = "keys.py:file_sha256"


def _write(root: Path, files: dict[str, str]) -> dict[str, Path]:
    root.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}
    for name, text in files.items():
        path = root / name
        path.write_bytes(text.encode("utf-8"))
        written[name] = path
    return written


def _run_counts(
    case_dir: Path, files: int, *, include_header: bool
) -> tuple[int, int]:
    written = _write(case_dir, files_including_header(files, include_header=include_header))
    sv_paths = [path for name, path in written.items() if name.endswith(".sv")]
    store_path = case_dir / "store.sqlite"

    cold = count_calls(
        lambda: analyze(sv_paths, jobs=1, store_path=store_path, use_cache=True, include_dirs=[str(case_dir)]),
        [HASH_COUNTER],
    )[HASH_COUNTER]

    holder: list[object] = []
    warm = count_calls(
        lambda: holder.append(
            analyze(sv_paths, jobs=1, store_path=store_path, use_cache=True, include_dirs=[str(case_dir)])
        ),
        [HASH_COUNTER],
    )[HASH_COUNTER]
    assert holder[0].cache_stats == {"hits": files, "misses": 0}
    return cold, warm


def test_shared_header_is_hashed_once_per_cold_and_warm_run(tmp_path: Path) -> None:
    cold_deltas: list[int] = []
    warm_deltas: list[int] = []
    for count in (4, 8, 16):
        cold_with, warm_with = _run_counts(tmp_path / f"n{count}" / "with_header", count, include_header=True)
        cold_without, warm_without = _run_counts(tmp_path / f"n{count}" / "without_header", count, include_header=False)
        assert cold_without == count
        assert warm_without == count
        assert cold_with == count + 1
        assert warm_with == count + 1
        cold_deltas.append(cold_with - cold_without)
        warm_deltas.append(warm_with - warm_without)

    assert cold_deltas == [1, 1, 1]
    assert warm_deltas == [1, 1, 1]
