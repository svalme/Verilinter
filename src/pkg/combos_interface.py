"""Tier 2, option 2: replaying an edit of a port, a parameter list or a default from the callers of the changed modules.

The interface of a module decides what its instantiation means: the widths of the ports the connections meet, the value of a
parameter the caller left to its default, and from that everything below. The stored combinations of the changed module
cannot say which parameters a caller wrote (a value equal to the old default reads the same), so the callers are replayed
instead: one generated top module instantiates the parent of each topmost changed module under the stored combination of
the parent, and the parent's own text gives the changed module what it gave it. A changed module that is a top module is
replayed itself, with no parameter given. The parent's combination is keyed by values its own parent gives, which an edit of
another file does not change, so one level up is enough. The merge puts the fresh instances under the stored path of each
root (`combos_structure.merge_descendants`) and replaces the combination of the parent itself.

Anything the replay cannot place returns None and the caller elaborates the whole run: a parent
with a parameter or a type its stored combination lacks, a name that leaves the parent, a compile error in a changed file or
a parent file.
"""
from __future__ import annotations

from dataclasses import dataclass

from .combos_promotion import Promotion, enclosing, instance_index
from .elaboration.combos_slices import declaring_file
from .elaboration.module_combos import ModuleCombinations, ModuleCombosRecord
from .elaboration.replay_wrapper import REPLAY_TOP, Request
from .source_keys.keys import ModuleKey


@dataclass(frozen=True)
class InterfaceRoots:
    promotion: Promotion  # what the replay instantiates, each request once
    stored: dict[str, list[str]]  # the replay path of each request -> its stored instance paths
    tops: frozenset[str]  # the replay paths that stand for a changed module that is a top module
    parents: dict[str, ModuleKey]  # the replay path of each parent request -> the parent module


def interface_roots(
    old: ModuleCombosRecord, old_by_file: dict[str, dict[ModuleKey, ModuleCombinations]], changed: list[str]
) -> InterfaceRoots | None:
    """The instances to replay for the modules of the changed files: for each topmost instance of such a module, its parent
    (a changed module that has none is its own root). A root below another is left out: the replay of the one above has it.
    No request when no changed module has an instance: nothing the walk reaches has changed."""
    at = instance_index(old)
    in_changed = {key for path in changed for key in old_by_file.get(path, {})}
    found: dict[Request, set[str]] = {}
    keys: dict[Request, ModuleKey] = {}
    top_requests: set[Request] = set()
    for key in in_changed:
        for instance in old.modules[key].instances:
            chain = [instance, *enclosing(instance, at)]
            last = max(index for index, path in enumerate(chain) if at[path][0] in in_changed)
            if last + 1 < len(chain):
                root = chain[last + 1]
                parent, params = at[root]
                request = (parent.name, params)
                keys[request] = parent
            else:
                root = chain[last]
                request = (at[root][0].name, ())
                top_requests.add(request)
            found.setdefault(request, set()).add(root)
    every = {path for paths in found.values() for path in paths}
    for request in list(found):
        found[request] = {path for path in found[request] if not any(path.startswith(f"{other}.") for other in every)}
        if not found[request]:
            del found[request]  # replayed already, as part of what is below a root above it
    requests = sorted(found)
    stored = {f"{REPLAY_TOP}.replay_{index}": sorted(found[request]) for index, request in enumerate(requests)}
    files = {declaring_file(keys[request]) for request in requests if request in keys}
    promotion = Promotion(requests, sorted(files), frozenset())
    return InterfaceRoots(
        promotion,
        stored,
        frozenset(f"{REPLAY_TOP}.replay_{index}" for index, request in enumerate(requests) if request in top_requests),
        {f"{REPLAY_TOP}.replay_{index}": keys[request] for index, request in enumerate(requests) if request in keys},
    )


def parent_requests(roots: InterfaceRoots) -> Promotion:
    """The requests of the parents alone: a top module takes no value the record could lack."""
    tops = {request for index, request in enumerate(roots.promotion.requests) if f"{REPLAY_TOP}.replay_{index}" in roots.tops}
    return Promotion(
        [request for request in roots.promotion.requests if request not in tops], roots.promotion.files, roots.promotion.pass_through
    )


def replace_parent_combinations(merged: ModuleCombosRecord, fresh: ModuleCombosRecord, roots: InterfaceRoots) -> set[str] | None:
    """Replace the combination of each parent (for the parameters it was replayed with) by the fresh one, keeping its stored
    instances. Returns the files of the parents, None when the fresh record has no such combination or the stored one is gone."""
    touched: set[str] = set()
    requests = roots.promotion.requests
    for replay, parent in roots.parents.items():
        params = requests[int(replay.rpartition("_")[2])][1]
        stored = merged.modules.get(parent)
        found = fresh.modules.get(parent)
        if stored is None or found is None or replay not in found.instances:
            return None
        replacement = found.combinations[found.instances[replay]]
        rebuilt = ModuleCombinations()
        rebuilt.combinations = [replacement if combination.params == params else combination for combination in stored.combinations]
        rebuilt.instances = dict(stored.instances)
        rebuilt.limited, rebuilt.capped_at, rebuilt.parameter_free = stored.limited, stored.capped_at, stored.parameter_free
        merged.modules[parent] = rebuilt
        touched.add(declaring_file(parent))
    return touched
