"""The module combinations of a file set: read from the stored slices when no input changed, else elaborated and stored.

The tiers of the design (cross-file width resolution): a cache hit elaborates nothing, and a whole-set run compiles every
file once and writes one slice for each file that declares modules. A store that cannot be read or written never stops a
run: the combinations are then built and returned without being stored.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from .analysis_store import AnalysisStore
from .combos_incremental import file_facts, single_file_edit
from .elaboration.combos_slices import Wanted, decode_slice, encode_slice, modules_by_file
from .elaboration.elaborated_widths import ElaboratedWidths
from .elaboration.module_combos import ModuleCombosRecord
from .elaboration.interface_profile import FileProfile, profile_of
from .elaboration.width_walker import build_from_trees, parse_set
from .source_keys.keys import normal_path
from .store.elaboration_slices import SliceToStore
from .store.keys import elaboration_keys


class ElaborationTier(StrEnum):
    CACHE_HIT = "cache_hit"  # nothing changed: no compilation
    SINGLE_FILE = "single_file"  # changed files with an unchanged interface: one small compilation
    WHOLE_SET = "whole_set"  # one compilation of every file


@dataclass(frozen=True)
class CombosResult:
    record: ModuleCombosRecord
    tier: ElaborationTier
    compilations: int
    rows_written: int
    files_compiled: int = 0
    widths: ElaboratedWidths | None = None  # the port connections of the same compilation, when a whole-set run made them


def combos_for_set(
    store: AnalysisStore | None,
    paths: list[Path],
    file_hashes: dict[str, str],
    header_dependencies: list[dict[str, str]],
    include_dirs: list[str] | None,
    defines: list[str] | None,
    wanted: Wanted | None = None,
    use_cache: bool = True,
) -> CombosResult:
    """The combinations of `paths`. `file_hashes` maps each file path to its content hash and `wanted` names the
    expressions a reader looks up (all of them when None). Uses `store` when given."""
    if store is None:
        widths, _ = _whole_run(paths, include_dirs, defines, wanted)
        return _whole_result(widths, wanted, 0, len(paths))
    set_id, input_key = elaboration_keys(file_hashes, header_dependencies, include_dirs, defines)
    headers = sorted(header_dependencies, key=lambda item: json.dumps(item, sort_keys=True))
    try:
        if use_cache:
            stored = _read(store, set_id, input_key)
            if stored is not None:
                return CombosResult(stored, ElaborationTier.CACHE_HIT, 0, 0)
            by_path = {normal_path(path): path for path in paths}
            hashes = {normal_path(path): digest for path, digest in file_hashes.items()}
            edit = single_file_edit(store, set_id, hashes, by_path, headers, include_dirs, defines, wanted)
            if edit is not None:
                written = store.store_elaboration_slices(set_id=set_id, input_key=input_key, meta=edit.meta, slices=edit.slices)
                return CombosResult(edit.record, ElaborationTier.SINGLE_FILE, 1, written, edit.compiled_files)
        widths, profiles = _whole_run(paths, include_dirs, defines, wanted)
        written = _write(store, set_id, input_key, widths.combos, file_hashes, wanted, profiles, headers)
    except sqlite3.Error:
        widths, _ = _whole_run(paths, include_dirs, defines, wanted)
        return _whole_result(widths, wanted, 0, len(paths))
    return _whole_result(widths, wanted, written, len(paths))


def _whole_result(widths: ElaboratedWidths, wanted: Wanted | None, written: int, files: int) -> CombosResult:
    """The result of a whole-set run. Its connections go with it only when a reader's `wanted` expressions kept the record
    free of expressions: the record of the connections alone holds none."""
    assert widths.combos is not None
    return CombosResult(widths.combos, ElaborationTier.WHOLE_SET, 1, written, files, widths.connections_only() if wanted is not None else None)


def _whole_run(
    paths: list[Path], include_dirs: list[str] | None, defines: list[str] | None, wanted: Wanted | None = None
) -> tuple[ElaboratedWidths, dict[str, FileProfile]]:
    """Every file compiled once: the record of the compilation (port connections and combinations), and the profile of each
    file."""
    manager, bag, trees = parse_set(paths, include_dirs, defines)
    profiles = {normal_path(path): profile_of(tree.root) for path, tree in zip(paths, trees)}
    return build_from_trees(trees, bag, with_combos=True, wanted=wanted), profiles


def _read(store: AnalysisStore, set_id: str, input_key: str) -> ModuleCombosRecord | None:
    """The record of the stored set, or None when it is missing, stored for other inputs or has an unreadable row."""
    if store.load_elaboration_meta(set_id=set_id, input_key=input_key) is None:
        return None
    slices = store.load_elaboration_slices(set_id=set_id)
    if slices is None:
        return None
    record = ModuleCombosRecord()
    try:
        for stored in slices.values():
            record.modules.update(decode_slice(stored.payload))
    except ValueError:
        return None
    return record


def _write(
    store: AnalysisStore,
    set_id: str,
    input_key: str,
    record: ModuleCombosRecord,
    file_hashes: dict[str, str],
    wanted: Wanted | None,
    profiles: dict[str, FileProfile],
    headers: list,
) -> int:
    hash_of = {normal_path(path): digest for path, digest in file_hashes.items()}
    slices: dict[str, SliceToStore] = {}
    for declaring, modules in modules_by_file(record).items():
        payload, slice_hash = encode_slice(modules, wanted)
        slices[declaring] = SliceToStore(hash_of.get(declaring, ""), slice_hash, payload)
    meta = {"files": file_facts(hash_of, profiles), "headers": headers}
    return store.store_elaboration_slices(set_id=set_id, input_key=input_key, meta=meta, slices=slices)
