"""Pipeline store and cache coordination: worker cache I/O, elaboration caching, and run recording."""
from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .analysis_store import AnalysisStore, FileHashCache
from .elaboration.elaborated_widths import ElaboratedWidths
from .elaboration.width_payload import from_payload, to_payload
from .elaboration.width_walker import build_elaborated_widths
from .vocabulary.findings.rule_selection import RuleSelection
from .semantic.symbol_table import SymbolTable
from .store.keys import elaboration_keys
from .workers import WorkerResult, warn_store_unavailable, worker_result_from_payload


@dataclass(frozen=True)
class CachedResultsBatch:
    """Split of input paths into cache hits and misses after checking the analysis store."""

    results_by_path: dict[str, WorkerResult]
    missed_paths: list[Path]
    file_records: list[dict[str, Any]]
    cache_hits: int


def open_store(store: Any, store_path: Path | None) -> Any:
    """Return an injected store or open `store_path`, falling back to None on SQLite errors."""
    if store is not None or store_path is None:
        return store
    try:
        return AnalysisStore(store_path)
    except sqlite3.Error as exc:
        warn_store_unavailable(store_path, exc)
        return None


def load_cached_worker_results(
    store: Any,
    paths: list[Path],
    *,
    use_cache: bool,
    resolved_selection: RuleSelection | None,
    include_dirs: list[str] | None,
    defines: list[str] | None,
    fingerprint_for: Callable[[Path], str | None],
    hash_cache: FileHashCache,
) -> CachedResultsBatch:
    """Load reusable cached `WorkerResult` payloads from `store` and list paths that need fresh runs."""
    file_records: list[dict[str, Any]] = []
    results_by_path: dict[str, WorkerResult] = {}
    missed_paths: list[Path] = []
    cache_hits = 0

    if store is None:
        return CachedResultsBatch(
            results_by_path=results_by_path,
            missed_paths=list(paths),
            file_records=file_records,
            cache_hits=cache_hits,
        )

    for path in paths:
        file_hash = hash_cache.sha256(path)
        payload = (
            store.load_cached_worker_result(
                file_path=str(path),
                file_hash=file_hash,
                rule_selection=resolved_selection,
                include_dirs=include_dirs,
                package_registry_fingerprint=fingerprint_for(path),
                defines=defines,
                hash_cache=hash_cache,
            )
            if use_cache
            else None
        )
        cached_result: WorkerResult | None = None
        if payload is not None:
            try:
                cached_result = worker_result_from_payload(payload)
            except (KeyError, TypeError, ValueError, AttributeError):
                cached_result = None
        if cached_result is not None:
            results_by_path[str(path)] = cached_result
            cache_hits += 1
            file_records.append({"file_path": str(path), "file_hash": file_hash, "cache_hit": True})
        else:
            missed_paths.append(path)
            file_records.append({"file_path": str(path), "file_hash": file_hash, "cache_hit": False})

    return CachedResultsBatch(
        results_by_path=results_by_path,
        missed_paths=missed_paths,
        file_records=file_records,
        cache_hits=cache_hits,
    )


def store_fresh_worker_results(
    store: Any,
    missed_paths: list[Path],
    fresh_results: list[WorkerResult],
    *,
    results_by_path: dict[str, WorkerResult],
    resolved_selection: RuleSelection | None,
    include_dirs: list[str] | None,
    defines: list[str] | None,
    fingerprint_for: Callable[[Path], str | None],
    hash_cache: FileHashCache,
) -> Any:
    """Merge fresh worker results into `results_by_path` and persist them in `store` when available."""
    for path, result in zip(missed_paths, fresh_results):
        results_by_path[str(path)] = result
        if store is not None:
            try:
                store.store_cached_worker_result(
                    file_path=str(path),
                    file_hash=hash_cache.sha256(path),
                    rule_selection=resolved_selection,
                    worker_result=asdict(result),
                    include_dirs=include_dirs,
                    package_registry_fingerprint=fingerprint_for(path),
                    defines=defines,
                    header_dependencies=result.header_dependencies,
                )
            except sqlite3.Error as exc:
                warn_store_unavailable(store.path, exc)
                store = None
    return store


def load_or_build_elaborated_widths(
    store: AnalysisStore | None,
    paths: list[Path],
    file_records: list[dict[str, Any]],
    results: list[WorkerResult],
    include_dirs: list[str] | None,
    defines: list[str] | None,
    use_cache: bool,
    known: ElaboratedWidths | None = None,
) -> ElaboratedWidths:
    """The elaborated widths of the file set: the stored record when no input changed, else built now and stored.
    The record holds the port connections only: the walk rules read the expressions from the record of their own file.
    `known` is the record of a compilation of this same set that was made for the combinations: it is used and stored in
    place of compiling the set again."""

    def build() -> ElaboratedWidths:
        return known if known is not None else build_elaborated_widths(paths, include_dirs, defines, with_expressions=False)

    if store is None or len(file_records) != len(paths):
        return build()
    set_id, input_key = elaboration_keys(
        {record["file_path"]: record["file_hash"] for record in file_records},
        [dependency for result in results for dependency in result.header_dependencies],
        include_dirs,
        defines,
    )
    widths: ElaboratedWidths | None = None
    try:
        payload = store.load_cached_elaboration(set_id=set_id, input_key=input_key) if use_cache else None
        if payload is not None:
            try:
                return from_payload(payload)
            except ValueError:
                pass
        widths = build()
        store.store_cached_elaboration(set_id=set_id, input_key=input_key, payload=to_payload(widths))
    except sqlite3.Error as exc:
        warn_store_unavailable(store.path, exc)
    return widths if widths is not None else build()


def record_analysis_run(
    store: Any,
    *,
    cwd: str,
    fmt: str,
    report_kind: str | None,
    jobs: int,
    rule_selection: RuleSelection | None,
    baseline_path: Path | None,
    file_records: list[dict[str, Any]],
    diagnostics: list[dict[str, Any]],
    symbol_table: SymbolTable,
) -> Any:
    """Persist the completed run record to `store`, returning None if storage fails."""
    if store is None:
        return None
    try:
        store.record_run(
            cwd=cwd,
            fmt=fmt,
            report_kind=report_kind,
            jobs=jobs,
            rule_selection=rule_selection,
            baseline_path=str(baseline_path) if baseline_path is not None else None,
            file_records=file_records,
            diagnostics=diagnostics,
            symbol_table=symbol_table,
        )
        return store
    except sqlite3.Error as exc:
        warn_store_unavailable(store.path, exc)
        return None
