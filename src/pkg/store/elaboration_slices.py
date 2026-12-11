"""The elaboration slices: what a whole-set elaboration found, stored one row for each file of the set.

`cached_elaboration_sets` holds one row for each elaborated file set (its inputs and set-level facts).
`cached_elaboration_files` holds one row for each file of the set that has something to store, with the file's content
hash and the hash of its slice. A write replaces only the rows whose slice changed, so an elaboration that changed the
widths of one file rewrites one row. The rows of a set go with the set (`ON DELETE CASCADE`)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import sqlite3
from typing import Any

from .connection import StoreConnection
from .timestamps import utc_now_iso

ELABORATION_SLICES_DDL = """

    CREATE TABLE IF NOT EXISTS cached_elaboration_sets (
        set_id TEXT PRIMARY KEY,
        input_key TEXT NOT NULL,
        cached_at TEXT NOT NULL,
        meta_json TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS cached_elaboration_files (
        set_id TEXT NOT NULL REFERENCES cached_elaboration_sets(set_id) ON DELETE CASCADE,
        file_path TEXT NOT NULL,
        file_hash TEXT NOT NULL,
        slice_hash TEXT NOT NULL,
        slice_json TEXT NOT NULL,
        PRIMARY KEY (set_id, file_path)
    );
"""


@dataclass(frozen=True)
class StoredSlice:
    """The row of one file: the content hash of the file it was made from, the hash of the slice and the slice."""

    file_hash: str
    slice_hash: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class SliceToStore:
    """A slice and the hashes it is stored under."""

    file_hash: str
    slice_hash: str
    payload: dict[str, Any]


class ElaborationSliceStore:
    """Sets and their per-file slices. A set is replaced when its `input_key` changes; its slices are updated by file."""

    def __init__(self, connection: StoreConnection) -> None:
        self._connection = connection

    def load_meta(self, *, set_id: str, input_key: str) -> dict[str, Any] | None:
        """The set-level facts when the set was stored for these inputs, else None (no row, other inputs, unreadable)."""
        try:
            with self._connection.transaction() as conn:
                row = conn.execute(
                    "SELECT meta_json FROM cached_elaboration_sets WHERE set_id = ? AND input_key = ?", (set_id, input_key)
                ).fetchone()
        except sqlite3.Error:
            return None
        return None if row is None else _loads(row["meta_json"])

    def load_set(self, *, set_id: str) -> tuple[str, dict[str, Any]] | None:
        """The input key and set-level facts of a stored set whatever inputs it was stored for, else None."""
        try:
            with self._connection.transaction() as conn:
                row = conn.execute("SELECT input_key, meta_json FROM cached_elaboration_sets WHERE set_id = ?", (set_id,)).fetchone()
        except sqlite3.Error:
            return None
        meta = None if row is None else _loads(row["meta_json"])
        return None if row is None or meta is None else (str(row["input_key"]), meta)

    def load_slices(self, *, set_id: str) -> dict[str, StoredSlice] | None:
        """Every slice of a set by file path, or None when any row is unreadable (the set is then rebuilt)."""
        try:
            with self._connection.transaction() as conn:
                rows = conn.execute(
                    "SELECT file_path, file_hash, slice_hash, slice_json FROM cached_elaboration_files WHERE set_id = ?",
                    (set_id,),
                ).fetchall()
        except sqlite3.Error:
            return None
        found: dict[str, StoredSlice] = {}
        for row in rows:
            payload = _loads(row["slice_json"])
            if payload is None:
                return None
            found[str(row["file_path"])] = StoredSlice(str(row["file_hash"]), str(row["slice_hash"]), payload)
        return found

    def store(self, *, set_id: str, input_key: str, meta: dict[str, Any], slices: dict[str, SliceToStore]) -> int:
        """Store a set and return the number of file rows written. A row whose file hash, slice hash and stored slice are
        unchanged is left as it is (the slice hash does not cover the instances, so a row whose instances changed is
        written again with the same slice hash), and a row of a file no longer in `slices` is removed. A set stored for other inputs keeps no
        slice that is not in `slices`, and its unchanged slices are kept."""
        written = 0
        with self._connection.transaction() as conn:
            conn.execute(
                """
                INSERT INTO cached_elaboration_sets(set_id, input_key, cached_at, meta_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(set_id) DO UPDATE SET
                    input_key = excluded.input_key, cached_at = excluded.cached_at, meta_json = excluded.meta_json
                """,
                (set_id, input_key, utc_now_iso(), json.dumps(meta, separators=(",", ":"))),
            )
            known = {
                str(row["file_path"]): (str(row["file_hash"]), str(row["slice_hash"]), str(row["slice_json"]))
                for row in conn.execute(
                    "SELECT file_path, file_hash, slice_hash, slice_json FROM cached_elaboration_files WHERE set_id = ?", (set_id,)
                )
            }
            for path in sorted(set(known) - set(slices)):
                conn.execute("DELETE FROM cached_elaboration_files WHERE set_id = ? AND file_path = ?", (set_id, path))
            for path, item in sorted(slices.items()):
                text = json.dumps(item.payload, separators=(",", ":"))
                if known.get(path) == (item.file_hash, item.slice_hash, text):
                    continue
                conn.execute(
                    """
                    INSERT INTO cached_elaboration_files(set_id, file_path, file_hash, slice_hash, slice_json)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(set_id, file_path) DO UPDATE SET
                        file_hash = excluded.file_hash, slice_hash = excluded.slice_hash, slice_json = excluded.slice_json
                    """,
                    (set_id, path, item.file_hash, item.slice_hash, text),
                )
                written += 1
        return written

    def prune(self, *, older_than_days: int) -> int:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=older_than_days)).isoformat()
        with self._connection.transaction() as conn:
            return int(conn.execute("DELETE FROM cached_elaboration_sets WHERE cached_at < ?", (cutoff,)).rowcount)

    def count_sets(self) -> int:
        with self._connection.transaction() as conn:
            return int(conn.execute("SELECT count(*) FROM cached_elaboration_sets").fetchone()[0])

    def count_files(self) -> int:
        with self._connection.transaction() as conn:
            return int(conn.execute("SELECT count(*) FROM cached_elaboration_files").fetchone()[0])


def _loads(text: object) -> dict[str, Any] | None:
    try:
        value = json.loads(str(text))
    except ValueError:
        return None
    return value if isinstance(value, dict) else None
