"""The notice for a module that has sites to judge but no elaborated instance, so no rule judged it.

A module that no instantiation reaches is a top and is elaborated by itself. A module that is instantiated only where the design
does not elaborate the instantiation (a generate branch the parameters switch off, or a module that is itself not elaborated)
is not a top and has no instance, so the rules that judge each instance have nothing to say about it. The notice says so once for
each such module, so the gap is visible and not a silent skip.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path

from ..source_keys.keys import ModuleKey, normal_path
from ..vocabulary.findings.category import RuleCategory
from ..vocabulary.findings.confidence import Confidence
from ..vocabulary.findings.severity import Severity

MODULE_NOT_ELABORATED_CODE = "MODULE_NOT_ELABORATED"

NotElaborated = tuple[str, str, int, int]  # the module's name, the normalized path of its file, and the line and column it starts at


def unelaborated_modules(modules: Iterable[ModuleKey | None], record: object) -> set[ModuleKey]:
    """The modules of `modules` (the modules the sites are in) that the elaborated design holds no instance of. A design with
    no elaborated module at all (nothing could be compiled) says nothing about any one module."""
    elaborated = record.modules
    if not elaborated:
        return set()
    return {module for module in modules if module is not None and module not in elaborated}


def declared_places(declarations: Iterable[Mapping]) -> dict[tuple[str, str], tuple[int, int]]:
    """Where each module is declared, by the normalized path of its file and its name: the `modules` the workers report."""
    places: dict[tuple[str, str], tuple[int, int]] = {}
    for declaration in declarations:
        location = declaration.get("location") or {}
        places.setdefault((normal_path(declaration["file"]), declaration["name"]), (int(location.get("line", 1)), int(location.get("col", 1))))
    return places


def not_elaborated_modules(
    keys: Iterable[ModuleKey], places: Mapping[tuple[str, str], tuple[int, int]]
) -> frozenset[NotElaborated]:
    """The notice entries of `keys`, each with the place its module is declared (line 1, column 1 when no declaration is known)."""
    return frozenset(
        (key.name, key.key.path, *places.get((key.key.path, key.name), (1, 1))) for key in keys
    )


def not_elaborated_diagnostics(found: Iterable[NotElaborated], file_name: str | Path) -> list[dict]:
    """A warning for each module declared in `file_name` that no instance of the elaborated design is of."""
    path = normal_path(file_name)
    return [
        {
            "code": MODULE_NOT_ELABORATED_CODE,
            "message": (
                f"Module '{name}' has no elaborated instance: every instantiation of it sits in a generate branch the design does "
                "not select, or in a module that is itself not elaborated, so the rules that judge each instance did not check it"
            ),
            "file": str(file_name),
            "line": line,
            "col": column,
            "severity": Severity.WARNING,
            "category": RuleCategory.ANALYSIS_LIMITS,
            "confidence": Confidence.ANALYSIS_LIMIT,
        }
        for name, module_path, line, column in sorted(found)
        if module_path == path
    ]


def whole_set_not_elaborated_diagnostics(judgments: object, file_names: Iterable[str | Path]) -> list[dict]:
    """The notices of the whole-set judgments for the analysed files."""
    return [
        diagnostic
        for file_name in file_names
        for diagnostic in not_elaborated_diagnostics(judgments.unelaborated_modules, file_name)
    ]
