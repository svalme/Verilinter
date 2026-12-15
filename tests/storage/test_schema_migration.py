"""An older store is migrated to the current layout: the stored whole-set width record and the width columns of the stored port
connections are dropped, and what else the store holds is kept."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from src.pkg.analysis_store import AnalysisStore
from src.pkg.store.schema import SCHEMA_VERSION

OLD_TABLES = """
    CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE cached_elaboration (
        set_id TEXT PRIMARY KEY, input_key TEXT NOT NULL, cached_at TEXT NOT NULL, record_json TEXT NOT NULL
    );
    INSERT INTO cached_elaboration VALUES ('set', 'key', '2026-01-01T00:00:00+00:00', '{}');
    CREATE TABLE analysis_run_connections (
        run_id INTEGER NOT NULL, instantiation_ordinal INTEGER NOT NULL, ordinal INTEGER NOT NULL, kind TEXT NOT NULL,
        port_name TEXT, expr_text TEXT, expr_name TEXT, expr_width INTEGER, expr_signed INTEGER,
        file TEXT, line INTEGER NOT NULL, col INTEGER NOT NULL,
        PRIMARY KEY (run_id, instantiation_ordinal, ordinal)
    );
    INSERT INTO analysis_run_connections VALUES (1, 0, 0, 'named', 'a', 'x', 'x', 8, 0, 'f.sv', 3, 5);
"""


def _old_store(path: Path, version: str) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.executescript(OLD_TABLES + f"INSERT INTO schema_meta VALUES ('schema_version', '{version}');")
        connection.commit()
    finally:
        connection.close()


def _table_names_and_columns(path: Path) -> tuple[set[str], set[str], str]:
    connection = sqlite3.connect(path)
    try:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        columns = {row[1] for row in connection.execute("PRAGMA table_info(analysis_run_connections)")}
        version = connection.execute("SELECT value FROM schema_meta WHERE key = 'schema_version'").fetchone()[0]
        return tables, columns, version
    finally:
        connection.close()


def test_a_version_5_store_loses_the_width_record_and_the_width_columns(tmp_path: Path) -> None:
    path = tmp_path / "old.sqlite"
    _old_store(path, "5")

    AnalysisStore(path)

    tables, columns, version = _table_names_and_columns(path)
    assert "cached_elaboration" not in tables
    assert {"expr_width", "expr_signed"}.isdisjoint(columns)
    assert {"port_name", "expr_text", "expr_name", "file", "line", "col"} <= columns
    assert version == SCHEMA_VERSION


def test_a_version_5_store_keeps_the_stored_connections(tmp_path: Path) -> None:
    path = tmp_path / "old.sqlite"
    _old_store(path, "5")

    AnalysisStore(path)

    connection = sqlite3.connect(path)
    try:
        row = connection.execute("SELECT port_name, expr_text, file, line, col FROM analysis_run_connections").fetchone()
    finally:
        connection.close()
    assert row == ("a", "x", "f.sv", 3, 5)


def test_a_version_3_store_reaches_the_current_layout(tmp_path: Path) -> None:
    path = tmp_path / "old.sqlite"
    _old_store(path, "3")

    AnalysisStore(path)

    tables, columns, version = _table_names_and_columns(path)
    assert "cached_elaboration" not in tables and "cached_elaboration_sets" in tables
    assert version == SCHEMA_VERSION


def test_a_new_store_has_neither_the_width_record_nor_the_width_columns(tmp_path: Path) -> None:
    path = tmp_path / "new.sqlite"

    AnalysisStore(path)

    tables, columns, version = _table_names_and_columns(path)
    assert "cached_elaboration" not in tables
    assert {"expr_width", "expr_signed"}.isdisjoint(columns)
    assert version == SCHEMA_VERSION
