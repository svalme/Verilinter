"""Unit and cross-run invalidation tests for `FileHashCache`."""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from src.pkg.store import keys as store_keys
from src.pkg.store.keys import FileHashCache, file_sha256
from tests.support.designs import files_including_header


def test_file_hash_cache_hashes_each_path_once_and_normalizes_paths(tmp_path: Path, monkeypatch) -> None:
    target = tmp_path / "a.sv"
    target.write_text("module a; endmodule\n", encoding="utf-8")
    expected = file_sha256(target)

    calls: list[Path] = []
    orig = store_keys.file_sha256

    def spy(path: Path) -> str:
        calls.append(path)
        return orig(path)

    monkeypatch.setattr(store_keys, "file_sha256", spy)
    cache = FileHashCache()

    assert cache.sha256(target) == expected
    assert cache.sha256(target.parent / "." / "a.sv") == expected
    assert cache.sha256_if_file(target) == expected
    assert len(calls) == 1


def test_file_hash_cache_records_missing_files_without_rehashing(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.svh"
    cache = FileHashCache()

    assert cache.sha256_if_file(missing) is None
    assert cache.sha256_if_file(missing) is None


def test_per_run_hash_cache_sees_same_size_header_edit_on_next_run(tmp_path: Path) -> None:
    written: dict[str, Path] = {}
    for name, text in files_including_header(3, include_header=True).items():
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        written[name] = path

    sv_paths = [path for name, path in written.items() if name.endswith(".sv")]
    header = written["shared.svh"]
    store_path = tmp_path / "store.sqlite"

    first = analyze(sv_paths, jobs=1, store_path=store_path, use_cache=True, include_dirs=[str(tmp_path)])
    assert first.cache_stats == {"hits": 0, "misses": 3}

    warm = analyze(sv_paths, jobs=1, store_path=store_path, use_cache=True, include_dirs=[str(tmp_path)])
    assert warm.cache_stats == {"hits": 3, "misses": 0}

    # Same byte length (`4` -> `8`), immediately after the warm run: a fresh per-run cache must still invalidate.
    header.write_text("localparam int SHARED_W = 8;\n", encoding="utf-8")
    after_edit = analyze(sv_paths, jobs=1, store_path=store_path, use_cache=True, include_dirs=[str(tmp_path)])
    assert after_edit.cache_stats == {"hits": 0, "misses": 3}
