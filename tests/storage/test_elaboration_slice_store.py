"""The elaboration slices are stored one row for each file of a set, and a write replaces only the rows that changed."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from src.pkg.analysis_store import AnalysisStore
from src.pkg.store.schema import SCHEMA_VERSION
from src.pkg.store.elaboration_slices import SliceToStore


def slice_of(file_hash: str, slice_hash: str, note: str = "") -> SliceToStore:
    return SliceToStore(file_hash, slice_hash, {"paths": [], "modules": [], "note": note})


def put(store: AnalysisStore, slices: dict[str, SliceToStore], input_key: str = "k1", meta: dict | None = None) -> int:
    return store.store_elaboration_slices(set_id="set", input_key=input_key, meta=meta or {}, slices=slices)


def test_a_stored_set_is_read_back(tmp_path: Path) -> None:
    store = AnalysisStore(tmp_path / "s.sqlite")
    assert put(store, {"a.sv": slice_of("fa", "sa"), "b.sv": slice_of("fb", "sb")}, meta={"limited": []}) == 2
    assert store.load_elaboration_meta(set_id="set", input_key="k1") == {"limited": []}
    found = store.load_elaboration_slices(set_id="set")
    assert found is not None and sorted(found) == ["a.sv", "b.sv"]
    assert (found["a.sv"].file_hash, found["a.sv"].slice_hash) == ("fa", "sa")


def test_the_meta_is_not_answered_for_other_inputs(tmp_path: Path) -> None:
    store = AnalysisStore(tmp_path / "s.sqlite")
    put(store, {"a.sv": slice_of("fa", "sa")})
    assert store.load_elaboration_meta(set_id="set", input_key="other") is None
    assert store.load_elaboration_meta(set_id="missing", input_key="k1") is None


def test_a_write_replaces_only_the_rows_whose_slice_changed(tmp_path: Path) -> None:
    store = AnalysisStore(tmp_path / "s.sqlite")
    put(store, {"a.sv": slice_of("fa", "sa"), "b.sv": slice_of("fb", "sb")})
    assert put(store, {"a.sv": slice_of("fa", "sa"), "b.sv": slice_of("fb", "sb2")}, "k2") == 1
    found = store.load_elaboration_slices(set_id="set")
    assert found["b.sv"].slice_hash == "sb2"


def test_a_slice_with_the_same_hashes_and_other_content_is_rewritten(tmp_path: Path) -> None:
    """The slice hash does not cover the instances: a row whose instances changed keeps its hash and must still be stored."""
    store = AnalysisStore(tmp_path / "s.sqlite")
    put(store, {"a.sv": slice_of("fa", "sa")})
    assert put(store, {"a.sv": slice_of("fa", "sa", "other instances")}, "k2") == 1
    assert store.load_elaboration_slices(set_id="set")["a.sv"].payload["note"] == "other instances"


def test_a_changed_file_hash_with_the_same_slice_rewrites_the_row(tmp_path: Path) -> None:
    store = AnalysisStore(tmp_path / "s.sqlite")
    put(store, {"a.sv": slice_of("fa", "sa")})
    assert put(store, {"a.sv": slice_of("fa2", "sa")}, "k2") == 1
    assert store.load_elaboration_slices(set_id="set")["a.sv"].file_hash == "fa2"


def test_a_file_that_left_the_set_loses_its_row(tmp_path: Path) -> None:
    store = AnalysisStore(tmp_path / "s.sqlite")
    put(store, {"a.sv": slice_of("fa", "sa"), "b.sv": slice_of("fb", "sb")})
    put(store, {"a.sv": slice_of("fa", "sa")}, "k2")
    assert sorted(store.load_elaboration_slices(set_id="set")) == ["a.sv"]


def test_an_unreadable_slice_row_makes_the_set_unreadable(tmp_path: Path) -> None:
    path = tmp_path / "s.sqlite"
    store = AnalysisStore(path)
    put(store, {"a.sv": slice_of("fa", "sa")})
    connection = sqlite3.connect(path)
    try:
        with connection:
            connection.execute("UPDATE cached_elaboration_files SET slice_json = 'not json'")
    finally:
        connection.close()
    assert store.load_elaboration_slices(set_id="set") is None


def test_pruning_removes_a_set_and_its_slices(tmp_path: Path) -> None:
    path = tmp_path / "s.sqlite"
    store = AnalysisStore(path)
    put(store, {"a.sv": slice_of("fa", "sa")})
    connection = sqlite3.connect(path)
    try:
        with connection:
            connection.execute("UPDATE cached_elaboration_sets SET cached_at = '2000-01-01T00:00:00+00:00'")
    finally:
        connection.close()
    store.prune_cache(older_than_days=1)
    assert store.elaboration_slices.count_sets() == 0
    assert store.elaboration_slices.count_files() == 0


def test_a_store_of_the_previous_layout_gains_the_slice_tables(tmp_path: Path) -> None:
    path = tmp_path / "s.sqlite"
    AnalysisStore(path)
    connection = sqlite3.connect(path)
    try:
        with connection:
            connection.execute("DROP TABLE cached_elaboration_files")
            connection.execute("DROP TABLE cached_elaboration_sets")
            connection.execute("UPDATE schema_meta SET value = '4' WHERE key = 'schema_version'")
    finally:
        connection.close()
    store = AnalysisStore(path)
    assert put(store, {"a.sv": slice_of("fa", "sa")}) == 1
    connection = sqlite3.connect(path)
    try:
        assert connection.execute("SELECT value FROM schema_meta WHERE key = 'schema_version'").fetchone()[0] == SCHEMA_VERSION
    finally:
        connection.close()
