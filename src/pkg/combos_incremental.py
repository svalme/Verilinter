"""The single-file fast path: elaborate only the files that changed and keep every other stored slice.

Entered only when every changed file is a plain module file whose fingerprint (everything but the bodies of its
procedural blocks, continuous assignments and declarations) is unchanged and no header changed. Then the instances of its
modules and the parameter values reaching them are the stored ones, so they are replayed: one generated top module
instantiates each changed module once for each of its stored combinations with those parameter values
(`replay_wrapper.py`). It is compiled with the changed files, the packages and other non-module files, and every file that
declares a module instantiated below the changed files. Anything the replay cannot reproduce returns None, and the caller
elaborates the whole run: a type parameter whose type has no plain spelling, a stored combination that does not come
back, a module name that appears or disappears, a name that reaches outside its instance, a compile error in a changed
file.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .analysis_store import AnalysisStore
from .elaboration.combos_slices import Wanted, declaring_file, decode_slice, encode_slice, modules_by_file
from .elaboration.interface_profile import EditKind, FileProfile, edit_kind, profile_of
from .elaboration.module_combos import ModuleCombinations, ModuleCombosRecord
from .combos_interface import interface_roots, parent_requests, replace_parent_combinations
from .combos_structure import merge_descendants, representative_paths, stored_paths_of_requests
from .combos_promotion import PROMOTION_MAX_SHARE, Promotion, depth_of, plan, takes_a_value_the_record_lacks
from .elaboration.replay_wrapper import REPLAY_TOP, Request, plain_type_spelling, replay_tree
from .elaboration.width_walker import build_from_trees, parse_set, top_bag
from .source_keys.keys import ModuleKey, normal_path
from .store.elaboration_slices import SliceToStore, StoredSlice


@dataclass(frozen=True)
class IncrementalResult:
    record: ModuleCombosRecord
    slices: dict[str, SliceToStore]
    meta: dict[str, Any]
    compiled_files: int


def file_facts(path_hashes: dict[str, str], profiles: dict[str, FileProfile]) -> dict[str, dict[str, Any]]:
    """The per-file part of a set's stored facts: content hash, fingerprint, whether the file is a plain module file and
    the module types it instantiates (the replay compiles everything below the changed files)."""
    return {
        path: {
            "hash": digest,
            "fingerprint": profiles[path].fingerprint,
            "interface": profiles[path].interface,
            "eligible": profiles[path].eligible,
            "instantiated": list(profiles[path].instantiated),
            "declared": list(profiles[path].declared),
        }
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
    if any("instantiated" not in item or "declared" not in item for item in facts.values()):
        return None  # stored before the instantiations were kept: elaborate whole once, which stores them
    try:
        old = ModuleCombosRecord()
        for item in stored.values():
            old.modules.update(decode_slice(item.payload))
    except ValueError:
        return None
    declared_in = {name: path for path, item in facts.items() for name in item["declared"]}
    old_by_file = modules_by_file(old)
    if any(found.limited for path in changed for found in old_by_file.get(path, {}).values()):
        return None  # the walk reached its cap in a changed module: the stored combinations are not all of them
    _, _, changed_trees = parse_set([paths[path] for path in changed], include_dirs, defines)
    profiles = {path: profile_of(tree.root) for path, tree in zip(changed, changed_trees)}
    kinds = {path: edit_kind(profiles[path], facts[path].get("fingerprint"), facts[path].get("interface")) for path in changed}
    if any(not profiles[path].eligible for path in changed):
        return None
    interface = any(kind is EditKind.INTERFACE for kind in kinds.values())  # what the callers pass and get may differ
    structural = interface or any(kind is EditKind.STRUCTURE for kind in kinds.values())  # the instances below may differ
    if structural and any(set(profiles[path].instantiated) != set(facts[path]["instantiated"]) for path in changed):
        return None  # a module type is instantiated that was not (or no longer is): which modules are tops may change
    if interface:
        edit = _interface_edit(old, old_by_file, changed, profiles, facts, declared_in, paths, include_dirs, defines, wanted)
        if edit is None:
            return None
        merged, touched, compile_files = edit
        return _result(merged, touched, compile_files, stored, changed, path_hashes, profiles, facts, meta, wanted)
    requests = _requests(changed, old_by_file)
    type_parameters = {pair for path in changed for pair in profiles[path].type_parameters}
    if any(
        (module, name) in type_parameters and not plain_type_spelling(value)
        for module, params in requests
        for name, value in params
    ):
        return None  # a type that the generated module cannot write back: elaborate whole
    replayed = _replay(requests, changed, profiles, facts, declared_in, paths, include_dirs, defines, wanted, descendants=structural)
    if replayed is None:
        return None
    fresh, compile_files = replayed
    if structural and (fresh.saw_outward_reference or fresh.watched_errors):
        return None  # a name that leaves an instance, or an error: the whole run (the promoted replay records the changed modules only)
    if fresh.saw_outward_reference or fresh.watched_errors:
        promoted = _promoted_replay(old, old_by_file, changed, profiles, facts, declared_in, paths, include_dirs, defines, wanted)
        if promoted is None:
            return None
        fresh, compile_files = promoted
    merged = _merge(old, old_by_file, fresh, set(changed))
    if merged is None:
        return None
    touched: set[str] = set()
    if structural:
        roots = representative_paths(old, stored_paths_of_requests(old, old_by_file, changed, requests))
        touched = None if roots is None else merge_descendants(merged, fresh, set(changed), roots)
        if touched is None:
            return None
    return _result(merged, touched, compile_files, stored, changed, path_hashes, profiles, facts, meta, wanted)


def _result(
    merged: ModuleCombosRecord,
    touched: set[str],
    compile_files: list[str],
    stored: dict[str, StoredSlice],
    changed: list[str],
    path_hashes: dict[str, str],
    profiles: dict[str, FileProfile],
    facts: dict,
    meta: dict[str, Any],
    wanted: Wanted | None,
) -> IncrementalResult:
    """The slices of the merged record: the changed files and the files whose modules the merge touched are written again, the
    others keep their stored row."""
    slices: dict[str, SliceToStore] = {}
    for file, modules in modules_by_file(merged).items():
        if file in changed or file in touched:
            payload, slice_hash = encode_slice(modules, wanted)
            slices[file] = SliceToStore(path_hashes[file], slice_hash, payload)
        else:
            kept: StoredSlice = stored[file]
            slices[file] = SliceToStore(kept.file_hash, kept.slice_hash, kept.payload)
    new_facts = {path: dict(item) for path, item in facts.items()}
    for path in changed:
        new_facts[path] = {
            "hash": path_hashes[path],
            "fingerprint": profiles[path].fingerprint,
            "interface": profiles[path].interface,
            "eligible": True,
            "instantiated": list(profiles[path].instantiated),
            "declared": list(profiles[path].declared),
        }
    return IncrementalResult(merged, slices, {**meta, "files": new_facts}, len(compile_files))


def _replay(
    requests: list[Request],
    changed: list[str],
    profiles: dict[str, FileProfile],
    facts: dict,
    declared_in: dict[str, str],
    paths: dict[str, Path],
    include_dirs: list[str] | None,
    defines: list[str] | None,
    wanted: Wanted | None,
    promotion: Promotion | None = None,
    descendants: bool = False,
    watch: frozenset[str] = frozenset(),
) -> tuple[ModuleCombosRecord, list[str]] | None:
    """Compile the changed files, what they need and the generated top, and walk the changed modules. With a promotion the
    top instantiates the ancestors, and the modules between them and the changed ones are walked through. The combinations
    that came back and the number of the files compiled; None when the walk left nothing."""
    extra = [] if promotion is None else promotion.files
    roots = [*changed, *extra]
    compile_files = _compile_files(roots, facts, declared_in, paths, profiles)
    if promotion is not None and len(compile_files) > PROMOTION_MAX_SHARE * len(paths):
        return None
    manager, _, trees = parse_set([paths[path] for path in compile_files], include_dirs, defines)
    bag = top_bag(defines, [REPLAY_TOP])
    types = {(module, name): type_name for path in roots for module, name, type_name in profiles[path].named_parameter_types}
    imports = list(dict.fromkeys(text for path in roots for text in profiles[path].imports))
    trees.append(replay_tree(promotion.requests if promotion is not None else requests, manager, bag, types, imports))
    built = build_from_trees(
        trees,
        bag,
        with_connections=False,
        with_combos=True,
        wanted=wanted,
        watch_hierarchical=True,
        watch_errors=frozenset(changed) | watch,
        only_modules=frozenset(module for module, _ in requests) | (_declared_in(compile_files, facts, profiles) if descendants else frozenset()),
        pass_through=frozenset([REPLAY_TOP]) | (promotion.pass_through if promotion is not None else frozenset()),
        promoted=promotion is not None,
    )
    return None if built.combos is None else (built.combos, compile_files)


def _interface_edit(
    old: ModuleCombosRecord,
    old_by_file: dict[str, dict[ModuleKey, ModuleCombinations]],
    changed: list[str],
    profiles: dict[str, FileProfile],
    facts: dict,
    declared_in: dict[str, str],
    paths: dict[str, Path],
    include_dirs: list[str] | None,
    defines: list[str] | None,
    wanted: Wanted | None,
) -> tuple[ModuleCombosRecord, set[str], list[str]] | None:
    """Replay the parents of the changed modules under their stored combinations (`combos_interface.py`) and merge what is
    found below them. The merged record, the files whose rows it touched and the files compiled; None when the whole run
    is needed."""
    roots = interface_roots(old, old_by_file, changed)
    if roots is not None and not roots.promotion.requests:
        kept = ModuleCombosRecord()
        kept.modules = {key: found for key, found in old.modules.items() if declaring_file(key) not in changed}
        return kept, set(), []  # no module of the changed files is instantiated: the walk never reaches them
    held = None if roots is None else representative_paths(old, roots.stored)
    if roots is None or held is None:
        return None
    unread = [path for path in roots.promotion.files if path not in profiles]
    if unread:
        _, _, trees = parse_set([paths[path] for path in unread], include_dirs, defines)
        profiles = {**profiles, **{path: profile_of(tree.root) for path, tree in zip(unread, trees)}}
    if takes_a_value_the_record_lacks(parent_requests(roots), profiles, declared_in, parameters=False):
        return None
    replayed = _replay(
        roots.promotion.requests, changed, profiles, facts, declared_in, paths, include_dirs, defines, wanted,
        roots.promotion, True, frozenset(roots.promotion.files),
    )
    if replayed is None:
        return None
    fresh, compile_files = replayed
    if fresh.saw_outward_reference or fresh.watched_errors or fresh.ancestor_collision:
        return None
    if fresh.names_outside_instance and takes_a_value_the_record_lacks(parent_requests(roots), profiles, declared_in):
        return None  # a name goes up into a parent: it may read a parameter the stored combination does not hold
    merged = ModuleCombosRecord()
    merged.modules = {key: found for key, found in old.modules.items() if declaring_file(key) not in changed}
    below = merge_descendants(merged, fresh, set(), held, roots.tops)
    parents = replace_parent_combinations(merged, fresh, roots)
    if below is None or parents is None:
        return None
    return merged, below | parents, compile_files


def _declared_in(files: list[str], facts: dict, profiles: dict[str, FileProfile]) -> frozenset[str]:
    """The modules the files declare: a replay below the changed modules walks any of them that an instance reaches."""
    return frozenset(name for path in files for name in (profiles[path].declared if path in profiles else facts[path]["declared"]))


def _promoted_replay(
    old: ModuleCombosRecord,
    old_by_file: dict[str, dict[ModuleKey, ModuleCombinations]],
    changed: list[str],
    profiles: dict[str, FileProfile],
    facts: dict,
    declared_in: dict[str, str],
    paths: dict[str, Path],
    include_dirs: list[str] | None,
    defines: list[str] | None,
    wanted: Wanted | None,
) -> tuple[ModuleCombosRecord, list[str]] | None:
    """Replay the changed modules below their enclosing instances, one level higher each time the compile still sees a
    name that leaves what was replayed, until the names stay inside, nothing is above, or the compile would cover most of
    the set. None when any of those stops it, or when two instances of a module that names outside itself have other
    widths with the same parameters (the record holds one answer for each)."""
    requests = _requests(changed, old_by_file)
    for level in range(1, depth_of(old) + 1):  # no instance has more levels above it than its path has parts
        promotion = plan(old, old_by_file, changed, level)
        if promotion is None:
            return None
        unread = [path for path in promotion.files if path not in profiles]
        if unread:
            _, _, trees = parse_set([paths[path] for path in unread], include_dirs, defines)
            profiles = {**profiles, **{path: profile_of(tree.root) for path, tree in zip(unread, trees)}}
        if takes_a_value_the_record_lacks(promotion, profiles, declared_in):
            return None
        replayed = _replay(requests, changed, profiles, facts, declared_in, paths, include_dirs, defines, wanted, promotion)
        if replayed is None:
            return None
        fresh, compile_files = replayed
        if fresh.ancestor_collision:
            return None
        if not fresh.saw_outward_reference and not fresh.watched_errors:
            return fresh, compile_files
    return None


def _compile_files(
    changed: list[str], facts: dict, declared_in: dict[str, str], paths: dict[str, Path], profiles: dict[str, FileProfile]
) -> list[str]:
    """The files to compile: the changed ones, every file that is not a plain module file, and every file that declares a
    module instantiated below them, at any depth. A module whose children are not all compiled has parameters that look
    width-affecting only because the analysis cannot see where they go."""
    wanted = set(changed) | {path for path, item in facts.items() if not item.get("eligible")}
    queue = sorted(wanted)
    while queue:
        path = queue.pop()
        names = profiles[path].instantiated if path in profiles else facts[path]["instantiated"]
        for name in names:
            file = declared_in.get(name)
            if file is not None and file not in wanted:
                wanted.add(file)
                queue.append(file)
    return sorted(wanted & set(paths))


def _requests(changed: list[str], old_by_file: dict[str, dict[ModuleKey, ModuleCombinations]]) -> list[Request]:
    """The stored combinations of the changed modules, each once: the instances the replay makes."""
    found: list[Request] = []
    for path in changed:
        for key, stored in old_by_file.get(path, {}).items():
            for params in sorted({combination.params for combination in stored.combinations}):
                found.append((key.name, params))
    return found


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
