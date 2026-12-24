"""What the analysis could not check, as data apart from the findings.

Five kinds of gap are collected from the judgments of the whole file set and the symbols of the files:

- a module the design does not elaborate at all (every instantiation of it sits in a generate branch the parameter values switch
  off, or in a module that is itself not elaborated, or a parameter has no default and nothing instantiates the module),
- a module that has more distinct parameter assignments than the walk covers (the widths recorded inside it may be incomplete),
- a module in which a generate loop ran past a limit and a write to an array was left with an unknown part,
- a place (a statement or expression) in an elaborated module that no instance holds, because it sits in a generate branch the
  parameter values switch off,
- a place outside every module (in a package, an interface or a class), which no instance of a module could judge.

None of them is a finding: they say what the rules that judge each instance skipped, not that the code is wrong. They are not in
the diagnostics, so they never mix with the errors and warnings and never change the exit code. The text of the report and of the
one-line note is written from this data by `cli/limits_text.py`.
"""
from __future__ import annotations

from dataclasses import dataclass

from .. import width_walker
from .not_elaborated_modules import NotElaborated
from .skipped_places import PlaceOutsideModule, SkippedPlace


CappedModule = tuple[str, str, int, int]  # the module's name, the file spelled as the user gave it, and the line and column it starts at
DefaultOnlyModule = tuple[str, str, int, str, int]  # name, file as the user gave it, line, why (`ShapeLimit.reason`), parameter combinations


@dataclass(frozen=True)
class AnalysisLimits:
    """The gaps of one run, with files spelled as the user gave them and every list in a fixed order."""

    unelaborated_modules: tuple[NotElaborated, ...] = ()
    capped_modules: tuple[CappedModule, ...] = ()
    capped_loops: tuple[CappedModule, ...] = ()
    skipped_places: tuple[SkippedPlace, ...] = ()
    outside_places: tuple[PlaceOutsideModule, ...] = ()
    # modules whose parameter combinations were not all walked, so their findings follow the default parameter values (`pipeline/shape_pass.py`)
    default_only_modules: tuple[DefaultOnlyModule, ...] = ()

    @property
    def empty(self) -> bool:
        return not (
            self.unelaborated_modules or self.capped_modules or self.capped_loops or self.skipped_places or self.outside_places
            or self.default_only_modules
        )


def limits_of(judgments: object | None) -> AnalysisLimits:
    """The gaps of the whole-set `judgments` for the files analysed; none when no judgment was made. The modules with a generate
    loop past its limit are not in the judgments and are added by the caller."""
    if judgments is None:
        return AnalysisLimits()
    analysed = set(judgments.paths)
    return AnalysisLimits(
        unelaborated_modules=tuple(
            sorted((name, judgments.file_of(path), line, column, reason) for name, path, line, column, reason in judgments.unelaborated_modules if path in analysed)
        ),
        capped_modules=tuple(
            sorted((name, judgments.file_of(path), line, column) for name, path, line, column in judgments.limited_modules if path in analysed)
        ),
        skipped_places=judgments.skipped_places_spelled(),
        outside_places=judgments.outside_places_spelled(),
    )


def bodies_per_module_limit() -> int:
    """How many distinct parameter assignments of one module the walk covers before the module is reported as capped."""
    return width_walker._MAX_BODIES_PER_MODULE
