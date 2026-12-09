"""The module combinations of a file set: read from the stored slices when no input changed, else elaborated and stored.

The tiers of the design (cross-file width resolution): a cache hit elaborates nothing, and a whole-set run compiles every
file once and writes one slice for each file that declares modules. A store that cannot be read or written never stops a
run: the combinations are then built and returned without being stored.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from .analysis_store import AnalysisStore
from .elaboration.combos_slices import Wanted, decode_slice, encode_slice, modules_by_file
from .elaboration.module_combos import ModuleCombosRecord
from .elaboration.width_walker import build_elaborated_widths
from .source_keys.keys import normal_path
from .store.elaboration_slices import SliceToStore
from .store.keys import elaboration_keys


class ElaborationTier(StrEnum):
    CACHE_HIT = "cache_hit"  # nothing changed: no compilation
    WHOLE_SET = "whole_set"  # one compilation of every file


@dataclass(frozen=True)
class CombosResult:
    record: ModuleCombosRecord
    tier: ElaborationTier
    compilations: int
    rows_written: int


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
        return CombosResult(_elaborate(paths, include_dirs, defines, wanted), ElaborationTier.WHOLE_SET, 1, 0)
    set_id, input_key = elaboration_keys(file_hashes, header_dependencies, include_dirs, defines)
    try:
        if use_cache:
            stored = _read(store, set_id, input_key)
            if stored is not None:
                return CombosResult(stored, ElaborationTier.CACHE_HIT, 0, 0)
        record = _elaborate(paths, include_dirs, defines, wanted)
        written = _write(store, set_id, input_key, record, file_hashes, wanted)
    except sqlite3.Error:
        return CombosResult(_elaborate(paths, include_dirs, defines, wanted), ElaborationTier.WHOLE_SET, 1, 0)
    return CombosResult(record, ElaborationTier.WHOLE_SET, 1, written)


def _elaborate(
    paths: list[Path], include_dirs: list[str] | None, defines: list[str] | None, wanted: Wanted | None = None
) -> ModuleCombosRecord:
    combos = build_elaborated_widths(paths, include_dirs, defines, with_combos=True, wanted=wanted).combos
    assert combos is not None
    return combos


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
) -> int:
    hash_of = {normal_path(path): digest for path, digest in file_hashes.items()}
    slices: dict[str, SliceToStore] = {}
    for declaring, modules in modules_by_file(record).items():
        payload, slice_hash = encode_slice(modules, wanted)
        slices[declaring] = SliceToStore(hash_of.get(declaring, ""), slice_hash, payload)
    meta = {"files": len(file_hashes), "slices": len(slices)}
    return store.store_elaboration_slices(set_id=set_id, input_key=input_key, meta=meta, slices=slices)
