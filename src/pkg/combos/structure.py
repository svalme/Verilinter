"""Tier 2, descendants only: merging what a replay found below the changed modules into the stored record.

An edit to the structure of a module (a value passed to a child, an override, an added or removed instance, a generate
condition) leaves its header as it was, so the parameter values reaching the module are the stored ones, and its instances
may differ. The replay of the stored combinations (`replay_wrapper.py`) records every module below the changed ones too,
under the path `<replay top>.replay_<n>` of the instance that stood for request `n`. A stored instance of the changed module
with the same parameters has the same hierarchy below it, so the instances found under the replay root are the instances
under each of those stored paths, with the root replaced.

A whole run records the instances below only one instance of a module for each set of parameters: the first it walks. The
others are noted as instances of the module and their subtrees are not entered. The merge keeps that shape: the fresh
instances go under the stored instance that held the stored ones, and when the stored record does not say which that was
(the module had nothing below it before) and the module has several stored instances, the whole run is taken. The same
holds a level lower: a module that has instances of its own and is also instantiated somewhere the edit does not touch has
its subtree recorded under whichever instance the walk reached first, and the merge cannot tell whether an instance it adds
or removes comes before that one, so such a module takes the whole run too.

For each module below the changed ones the merge drops its stored instances under a stored instance of a changed module,
adds the fresh ones under the stored paths, keeps the combinations that an instance still uses and drops the others. A
module that this leaves with no instance is no longer in the record, as in a whole run. Anything it cannot place returns
None and the caller elaborates the whole run.
"""
from __future__ import annotations

from ..elaboration.combos.slices import declaring_file
from ..elaboration.combos.model import Combination, ModuleCombinations, ModuleCombosRecord
from ..elaboration.replay_wrapper import REPLAY_TOP, Request
from ..source_keys.keys import ModuleKey


def representative_paths(
    old: ModuleCombosRecord, roots: dict[str, list[str]]
) -> dict[str, list[str]] | None:
    """For each replay root, the one stored instance whose subtree the whole run recorded: the one that held instances
    before. None when a root has several stored instances and none held any."""
    found: dict[str, list[str]] = {}
    for root, stored in roots.items():
        holding = [path for path in stored if any(item.startswith(f"{path}.") for found_ in old.modules.values() for item in found_.instances)]
        if len(holding) > 1:
            return None  # two subtrees recorded: not the shape of a whole run
        if not holding and len(stored) > 1:
            return None
        found[root] = holding or stored
    return found


def stored_paths_of_requests(
    old: ModuleCombosRecord, old_by_file: dict[str, dict[ModuleKey, ModuleCombinations]], changed: list[str], requests: list[Request]
) -> dict[str, list[str]]:
    """For the replay root of each request, the stored instance paths of the changed module with those parameters."""
    by_request: dict[tuple[str, tuple], list[str]] = {}
    for path in changed:
        for key, found in old_by_file.get(path, {}).items():
            for instance, index in found.instances.items():
                by_request.setdefault((key.name, found.combinations[index].params), []).append(instance)
    return {f"{REPLAY_TOP}.replay_{index}": sorted(by_request.get(request, [])) for index, request in enumerate(requests)}


def merge_descendants(
    merged: ModuleCombosRecord,
    fresh: ModuleCombosRecord,
    changed: set[str],
    roots: dict[str, list[str]],
    tops: frozenset[str] = frozenset(),
) -> set[str] | None:
    """Update `merged` (the stored record with the changed modules already replaced) with the modules below them. Returns
    the files whose modules were touched, or None when the fresh record cannot be placed. A root in `tops` stands for a module
    that is replayed itself: its own instance goes to the stored path too."""
    below: dict[ModuleKey, dict[str, Combination]] = {}
    for key, found in fresh.modules.items():
        if found.limited or found.capped_at is not None:
            return None
        if any("{" in value for combination in found.combinations for _, value in combination.params):
            return None  # a type written out (a struct or an enum) is named by the compilation: another compilation names it otherwise
        for path, index in found.instances.items():
            root, _, rest = _split(path)
            if root not in roots:
                return None  # an instance that no replay root holds
            if not rest:
                if root in tops:
                    for stored in roots[root]:
                        below.setdefault(key, {})[stored] = found.combinations[index]
                continue  # the replayed instance itself: merged by the caller
            if declaring_file(key) in changed:
                return None  # a changed module below a changed module: its instances are not the stored ones
            for stored in roots[root]:
                below.setdefault(key, {})[f"{stored}.{rest}"] = found.combinations[index]
    removed = tuple(f"{stored}." for paths in roots.values() for stored in paths)
    if _reaches_a_kind_with_children(merged, fresh, below, removed):
        return None
    touched: set[str] = set()
    for key in list(set(below) | {key for key, found in merged.modules.items() if _holds_under(found, removed)}):
        if declaring_file(key) in changed:
            continue
        stored_found = merged.modules.get(key)
        if stored_found is not None and (stored_found.limited or stored_found.capped_at is not None):
            return None
        instances: dict[str, Combination] = {}
        if stored_found is not None:
            for path, index in stored_found.instances.items():
                if not path.startswith(removed):
                    instances[path] = stored_found.combinations[index]
        known = {combination.params: combination for combination in instances.values()}  # what the instances that stay say
        for path, combination in below.get(key, {}).items():
            kept = known.get(combination.params)
            if kept is not None and kept != combination:
                return None  # the same parameters gave other widths: not the module the stored record describes
            instances[path] = kept if kept is not None else combination
        touched.add(declaring_file(key))
        if not instances:
            merged.modules.pop(key, None)
            continue
        rebuilt = ModuleCombinations()
        index_of: dict[tuple, int] = {}
        for path, combination in sorted(instances.items()):
            if combination.params not in index_of:
                index_of[combination.params] = len(rebuilt.combinations)
                rebuilt.combinations.append(combination)
            rebuilt.instances[path] = index_of[combination.params]
        merged.modules[key] = rebuilt
    return touched


def _reaches_a_kind_with_children(
    merged: ModuleCombosRecord, fresh: ModuleCombosRecord, below: dict[ModuleKey, dict[str, Combination]], removed: tuple[str, ...]
) -> bool:
    """Whether an instance the edit removes or adds is of a module that has instances of its own and has another instance
    outside what the edit replaces. Whichever of the instances the whole run walks first holds the subtree, and the merge
    does not know that order."""
    staying: set[tuple[ModuleKey, tuple]] = set()
    leaving: list[tuple[ModuleKey, str, tuple]] = []
    every_path = [path for found in merged.modules.values() for path in found.instances]
    for key, found in merged.modules.items():
        for path, index in found.instances.items():
            kind = (key, found.combinations[index].params)
            if path.startswith(removed):
                leaving.append((kind[0], path, kind[1]))
            else:
                staying.add(kind)
    for key, path, params in leaving:
        if (key, params) in staying and any(other.startswith(f"{path}.") for other in every_path):
            return True
    added = [path for found in below.values() for path in found]
    for key, paths in below.items():
        for path, combination in paths.items():
            if (key, combination.params) in staying and any(other.startswith(f"{path}.") for other in added):
                return True
    return False


def _split(path: str) -> tuple[str, str, str]:
    """The replay root of an instance path (`<replay top>.replay_<n>`), and the path below it."""
    parts = path.split(".", 2)
    return ".".join(parts[:2]), "", parts[2] if len(parts) > 2 else ""


def _holds_under(found: ModuleCombinations, prefixes: tuple[str, ...]) -> bool:
    return any(path.startswith(prefixes) for path in found.instances)

