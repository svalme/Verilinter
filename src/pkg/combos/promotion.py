"""Promoting the root of a single-file replay to an ancestor of the changed module.

A changed module that names something outside its own instance (a module above it, a sibling, a signal of an enclosing
instance) cannot be replayed alone: the value of the name is the one the instances around it give. The stored record
holds every instance path of the module and the parameter values of every module on it, so the ancestor can be
replayed instead: one generated top module instantiates the ancestor with its stored values, the walk passes through the
modules between the ancestor and the changed module, and only the changed module records.

The planner climbs one instance at a time (`plan`), because what the module names decides how far up it must go and the
name is read by the compile, not by the planner: a name by module, by instance, to a sibling or through several levels all
take the same step, the nearest enclosing instance, and the caller replays and looks at what the compile saw. It stops
where nothing is above, where the compile would cover most of the set (`PROMOTION_MAX_SHARE`) or where the ancestor takes
a value the record cannot give.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..elaboration.combos.slices import declaring_file
from ..elaboration.combos.interface_profile import FileProfile
from ..elaboration.combos.model import ModuleCombinations, ModuleCombosRecord
from ..elaboration.replay_wrapper import Request, plain_type_spelling
from ..source_keys.keys import ModuleKey

PROMOTION_MAX_SHARE = 0.5
"""The share of the files of the set that a promoted compile may cover. Above it the compile costs about what the whole run
costs, and the whole run is taken without paying for a replay that would be thrown away (a core that instantiates nearly the
whole repository)."""


@dataclass(frozen=True)
class Promotion:
    requests: list[Request]  # the ancestors to instantiate, each with a stored combination
    files: list[str]  # the files that declare them
    pass_through: frozenset[str]  # the ancestors and every module between them and a changed module


def instance_index(old: ModuleCombosRecord) -> dict[str, tuple[ModuleKey, tuple]]:
    """Every stored instance path, with the module at it and the width-affecting parameter values it has there."""
    found: dict[str, tuple[ModuleKey, tuple]] = {}
    for key, stored in old.modules.items():
        for path, index in stored.instances.items():
            found[path] = (key, stored.combinations[index].params)
    return found


def depth_of(old: ModuleCombosRecord) -> int:
    """The most parts any stored instance path has: the number of levels the deepest instance can climb is one less."""
    return max((len(path.split(".")) for stored in old.modules.values() for path in stored.instances), default=0)


def enclosing(path: str, at: dict[str, tuple[ModuleKey, tuple]]) -> list[str]:
    """The instance paths above `path`, the nearest first (a generate block or an array element on the way is not one)."""
    parts = path.split(".")
    return [prefix for prefix in (".".join(parts[:cut]) for cut in range(len(parts) - 1, 0, -1)) if prefix in at]


def plan(
    old: ModuleCombosRecord,
    old_by_file: dict[str, dict[ModuleKey, ModuleCombinations]],
    changed: list[str],
    level: int,
) -> Promotion | None:
    """The replay `level` instances above each changed module (a module with fewer above it stops at its top). None when a
    changed module has nothing above it, or when no instance goes higher than at the level before."""
    at = instance_index(old)
    requests: set[Request] = set()
    files: set[str] = set()
    passing: set[str] = set()
    climbed = False
    for path in changed:
        for key, stored in old_by_file.get(path, {}).items():
            for instance in stored.instances:
                above = enclosing(instance, at)
                if not above:
                    return None
                chosen = above[min(level, len(above)) - 1]
                climbed = climbed or level <= len(above)
                ancestor, params = at[chosen]
                requests.add((ancestor.name, params))
                files.add(declaring_file(ancestor))
                passing.add(ancestor.name)
                passing.update(at[between][0].name for between in above[: min(level, len(above)) - 1])
    if not climbed:
        return None
    return Promotion(sorted(requests), sorted(files), frozenset(passing))


def takes_a_value_the_record_lacks(
    promotion: Promotion, profiles: dict[str, FileProfile], by_file_of: dict[str, str], parameters: bool = True
) -> bool:
    """Whether an ancestor has a parameter that its stored combination does not name, or a type the generated module cannot
    write. The record keeps the parameters that reach a width, and a name that goes up may read any other one: the replay
    would give it its default, which the instance may not have had. Without `parameters` only the types are checked: the caller
    knows that no name goes up."""
    for module, params in promotion.requests:
        profile = profiles.get(by_file_of.get(module, ""))
        if profile is None:
            return True
        given = {name for name, _ in params}
        if parameters and any(name not in given for owner, name in profile.parameters if owner == module):
            return True
        types = {pair for pair in profile.type_parameters}
        if any((module, name) in types and not plain_type_spelling(value) for name, value in params):
            return True
    return False
