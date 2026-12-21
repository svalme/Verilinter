"""The modules that have sites to judge but no elaborated instance, so no rule judged them.

A module that no instantiation reaches is a top and is elaborated by itself, unless a parameter has no default: then nothing
gives the parameter a value and the body is never built. A module that is instantiated only where the design does not elaborate
the instantiation (a generate branch the parameters switch off, or a module that is itself not elaborated) is not a top and has
no instance. In both cases the rules that judge each instance have nothing to say about it. These modules are listed in the
analysis limits report (`cli/limits_text.py`) with the reason, so the gap is visible and not a silent skip.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping

from ...source_keys.keys import ModuleKey, normal_path
from ...vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason

# the module's name, the normalized path of its file, the line and column it starts at, and why no instance is elaborated
NotElaborated = tuple[str, str, int, int, ConstantUnknownReason]


def unelaborated_modules(modules: Iterable[ModuleKey | None], record: object) -> set[ModuleKey]:
    """The modules of `modules` (the modules the sites are in) that the elaborated design holds no instance of. A design with
    no elaborated module at all (nothing could be compiled) says nothing about any one module."""
    elaborated = record.modules
    if not elaborated:
        return set()
    return {module for module in modules if module is not None and module not in elaborated}


def unbuilt_modules(modules: Iterable[ModuleKey | None], record: object) -> set[ModuleKey]:
    """The modules of `modules` that the elaborated design holds but never built: a parameter has no default and no instance gives
    it a value (`ModuleCombinations.never_built`)."""
    elaborated = record.modules
    return {module for module in modules if module is not None and module in elaborated and elaborated[module].never_built}


def declared_places(declarations: Iterable[Mapping]) -> dict[tuple[str, str], tuple[int, int]]:
    """Where each module is declared, by the normalized path of its file and its name: the `modules` the workers report."""
    places: dict[tuple[str, str], tuple[int, int]] = {}
    for declaration in declarations:
        location = declaration.get("location") or {}
        places.setdefault((normal_path(declaration["file"]), declaration["name"]), (int(location.get("line", 1)), int(location.get("col", 1))))
    return places


def not_elaborated_modules(
    keys: Iterable[ModuleKey], places: Mapping[tuple[str, str], tuple[int, int]], reason: ConstantUnknownReason
) -> frozenset[NotElaborated]:
    """The entries of `keys`, each with the place its module is declared (line 1, column 1 when no declaration is known) and
    the `reason` no instance of them is elaborated."""
    return frozenset(
        (key.name, key.key.path, *places.get((key.key.path, key.name), (1, 1)), reason) for key in keys
    )
