"""The single-file fast path: elaborate only the files that changed and keep every other stored slice.

Entered only when every changed file is a plain module file whose fingerprint (everything but the bodies of its
procedural blocks, continuous assignments and declarations) is unchanged, no module of it has a type parameter and
no header changed. Then the instances
of its modules and the parameter values reaching them are the stored ones, so they are replayed: each stored combination
of each changed module is compiled as the one top module with those parameter values, together with the changed files,
the packages and other non-module files, and the files that declare the modules the changed files instantiate. Anything
the replay cannot reproduce (a stored combination that does not come back, a module name that appears or disappears,
an expression that names something through a hierarchy) returns None, and the caller elaborates the whole run.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .analysis_store import AnalysisStore
from .elaboration.combos_slices import Wanted, declaring_file, decode_slice, encode_slice, modules_by_file
from .elaboration.interface_profile import FileProfile, profile_of
from .elaboration.module_combos import ModuleCombinations, ModuleCombosRecord
from .elaboration.width_walker import build_from_trees, parse_set, pinned_bag
from .source_keys.keys import ModuleKey, normal_path
from .store.elaboration_slices import SliceToStore, StoredSlice


@dataclass(frozen=True)
class IncrementalResult:
    record: ModuleCombosRecord
    slices: dict[str, SliceToStore]
    meta: dict[str, Any]
    compiled_files: int


def file_facts(path_hashes: dict[str, str], profiles: dict[str, FileProfile]) -> dict[str, dict[str, Any]]:
    """The per-file part of a set's stored facts: content hash, fingerprint and whether the file is a plain module file."""
    return {
        path: {"hash": digest, "fingerprint": profiles[path].fingerprint, "eligible": profiles[path].eligible}
        for path, digest in path_hashes.items()
    }


def single_file_edit(
    store: AnalysisStore,
    set_id: str,
    path_hashes: dict[str, str],
    paths: dict[str, Path],
    headers: list,
    include_dirs: list[str] | None,
    defines: list[str] | None,
    wanted: Wanted | None,
) -> IncrementalResult | None:
    """`path_hashes` and `paths` are by normal path. None when the fast path does not apply."""
    previous = store.load_elaboration_set(set_id=set_id)
    if previous is None:
        return None
    meta = previous[1]
    facts = meta.get("files")
    if not isinstance(facts, dict) or meta.get("headers") != headers or set(facts) != set(path_hashes):
        return None
    changed = sorted(path for path, digest in path_hashes.items() if facts[path].get("hash") != digest)
    stored = store.load_elaboration_slices(set_id=set_id)
    if not changed or stored is None or any(not facts[path].get("eligible") for path in changed):
        return None
    try:
        old = ModuleCombosRecord()
        for item in stored.values():
            old.modules.update(decode_slice(item.payload))
    except ValueError:
        return None
    declared_in = {key.name: declaring_file(key) for key in old.modules}
    old_by_file = modules_by_file(old)
    _, _, changed_trees = parse_set([paths[path] for path in changed], include_dirs, defines)
    profiles = {path: profile_of(tree.root) for path, tree in zip(changed, changed_trees)}
    if any(
        not profiles[path].eligible
        or profiles[path].has_type_parameter
        or profiles[path].fingerprint != facts[path].get("fingerprint")
        for path in changed
    ):
        return None
    compile_files = _compile_files(changed, facts, declared_in, paths, profiles)
    manager, bag, trees = parse_set([paths[path] for path in compile_files], include_dirs, defines)
    runs: list[ModuleCombosRecord] = []
    facts_cache: dict = {}  # the trees are shared by every round, so each definition is read once
    for tops, overrides in _rounds(changed, old_by_file):
        record = build_from_trees(trees, pinned_bag(defines, tops, overrides), with_combos=True, wanted=wanted, watch_hierarchical=True, only_modules=frozenset(tops), facts_cache=facts_cache).combos
        if record is None or record.saw_hierarchical_reference:
            return None
        runs.append(record)
    fresh = _union(runs)
    merged = _merge(old, old_by_file, fresh, set(changed))
    if merged is None:
        return None
    slices: dict[str, SliceToStore] = {}
    for file, modules in modules_by_file(merged).items():
        if file in changed:
            payload, slice_hash = encode_slice(modules, wanted)
            slices[file] = SliceToStore(path_hashes[file], slice_hash, payload)
        else:
            kept: StoredSlice = stored[file]
            slices[file] = SliceToStore(kept.file_hash, kept.slice_hash, kept.payload)
    new_facts = {path: dict(item) for path, item in facts.items()}
    for path in changed:
        new_facts[path] = {"hash": path_hashes[path], "fingerprint": profiles[path].fingerprint, "eligible": True}
    return IncrementalResult(merged, slices, {**meta, "files": new_facts}, len(compile_files))


def _compile_files(
    changed: list[str], facts: dict, declared_in: dict[str, str], paths: dict[str, Path], profiles: dict[str, FileProfile]
) -> list[str]:
    """The files to compile: the changed ones, every file that is not a plain module file, and the files that declare the
    modules the changed files instantiate."""
    wanted = set(changed) | {path for path, item in facts.items() if not item.get("eligible")}
    for path in changed:
        for name in profiles[path].instantiated:
            if name in declared_in:
                wanted.add(declared_in[name])
    return sorted(wanted & set(paths))


def _rounds(
    changed: list[str], old_by_file: dict[str, dict[ModuleKey, ModuleCombinations]]
) -> list[tuple[list[str], dict[str, str]]]:
    """The compilations to make, each as (tops, parameter values). A parameter value is given by name to every top that has
    the parameter, so two combinations share a compilation only when they agree on every parameter name they have in
    common."""
    rounds: list[tuple[list[str], dict[str, str]]] = []
    for path in changed:
        for key, found in old_by_file.get(path, {}).items():
            for params in sorted({combination.params for combination in found.combinations}):
                for tops, overrides in rounds:
                    if key.name not in tops and all(overrides.get(name, value) == value for name, value in params):
                        break
                else:
                    tops, overrides = [], {}
                    rounds.append((tops, overrides))
                tops.append(key.name)
                overrides.update(params)
    return rounds


def _union(runs: list[ModuleCombosRecord]) -> ModuleCombosRecord:
    """The combinations of every run, by module and parameters (a combination reached twice has the same entries)."""
    union = ModuleCombosRecord()
    seen: set[tuple[ModuleKey, tuple]] = set()
    for record in runs:
        for key, found in record.modules.items():
            target = union.module(key)
            for combination in found.combinations:
                if (key, combination.params) not in seen:
                    seen.add((key, combination.params))
                    target.combinations.append(combination)
    return union


def _merge(
    old: ModuleCombosRecord,
    old_by_file: dict[str, dict[ModuleKey, ModuleCombinations]],
    fresh: ModuleCombosRecord,
    changed: set[str],
) -> ModuleCombosRecord | None:
    """The stored record with the modules of the changed files replaced by the fresh ones, matched by name inside each
    file (an edit moves the offsets a module is keyed by). None when a name, a stored combination or an instance is lost."""
    fresh_by_file = modules_by_file(fresh)
    merged = ModuleCombosRecord()
    for key, found in old.modules.items():
        if declaring_file(key) not in changed:
            merged.modules[key] = found
    for file in changed:
        before = old_by_file.get(file, {})
        after = {key.name: (key, found) for key, found in fresh_by_file.get(file, {}).items()}
        if {key.name for key in before} != set(after):
            return None
        for old_key, old_found in before.items():
            new_key, new_found = after[old_key.name]
            by_params = {combination.params: combination for combination in new_found.combinations}
            rebuilt = ModuleCombinations()
            index_of: dict[tuple, int] = {}
            for path, index in sorted(old_found.instances.items()):
                params = old_found.combinations[index].params
                if params not in by_params:
                    return None
                if params not in index_of:
                    index_of[params] = len(rebuilt.combinations)
                    rebuilt.combinations.append(by_params[params])
                rebuilt.instances[path] = index_of[params]
            merged.modules[new_key] = rebuilt
    return merged
