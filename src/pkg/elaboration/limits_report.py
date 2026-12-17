"""What the analysis could not check, as one report apart from the findings.

Four kinds of gap are collected from the judgments of the whole file set:

- a module the design does not elaborate at all (every instantiation of it sits in a generate branch the parameter values switch
  off, or in a module that is itself not elaborated),
- a module that has more distinct parameter assignments than the walk covers (the widths recorded inside it may be incomplete),
- a place (a statement or expression) in an elaborated module that no instance holds, because it sits in a generate branch the
  parameter values switch off,
- a place outside every module (in a package, an interface or a class), which no instance of a module could judge.

None of them is a finding: they say what the rules that judge each instance skipped, not that the code is wrong. They are not in
the diagnostics, so they never mix with the errors and warnings and never change the exit code. `--report limits` prints them, and a
normal run writes one line saying how many there are.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import width_walker
from .not_elaborated_modules import NotElaborated
from .skipped_places import PlaceOutsideModule, SkippedPlace

CappedModule = tuple[str, str, int, int]  # the module's name, the file spelled as the user gave it, and the line and column it starts at


@dataclass(frozen=True)
class AnalysisLimits:
    """The gaps of one run, with files spelled as the user gave them and every list in a fixed order."""

    unelaborated_modules: tuple[NotElaborated, ...] = ()
    capped_modules: tuple[CappedModule, ...] = ()
    skipped_places: tuple[SkippedPlace, ...] = ()
    outside_places: tuple[PlaceOutsideModule, ...] = ()

    @property
    def empty(self) -> bool:
        return not (self.unelaborated_modules or self.capped_modules or self.skipped_places or self.outside_places)


def limits_of(judgments: object | None) -> AnalysisLimits:
    """The gaps of the whole-set `judgments` for the files analysed; none when no judgment was made."""
    if judgments is None:
        return AnalysisLimits()
    analysed = set(judgments.paths)
    return AnalysisLimits(
        unelaborated_modules=tuple(
            sorted((name, judgments.file_of(path), line, column) for name, path, line, column in judgments.unelaborated_modules if path in analysed)
        ),
        capped_modules=tuple(
            sorted((name, judgments.file_of(path), line, column) for name, path, line, column in judgments.limited_modules if path in analysed)
        ),
        skipped_places=judgments.skipped_places_spelled(),
        outside_places=judgments.outside_places_spelled(),
    )


def limits_note(limits: AnalysisLimits) -> str:
    """The one line of a normal run, or nothing when there is no gap."""
    if limits.empty:
        return ""
    parts = [
        text
        for text in (
            _counted(len(limits.unelaborated_modules), "module", "with no elaborated instance"),
            _counted(len(limits.capped_modules), "module", "past the body cap"),
            _counted(len(limits.skipped_places), "place", "not checked"),
            _counted(len(limits.outside_places), "place", "outside any module"),
        )
        if text
    ]
    return f"note: analysis limits: {', '.join(parts)}; run with --report limits to list them\n"


def render_limits_report(limits: AnalysisLimits) -> str:
    """The text of `--report limits`."""
    if limits.empty:
        return "No analysis limits: every module and place the rules judge per instance was elaborated.\n"
    out = [
        "Analysis limits: what the rules that judge each instance did not check. These are not findings and say nothing about the code.\n"
    ]
    if limits.unelaborated_modules:
        out.append(
            f"\nModules with no elaborated instance ({len(limits.unelaborated_modules)}): every instantiation of the module sits in a "
            "generate branch the parameter values switch off, or in a module that is itself not elaborated. A different parameter value "
            "or top module may elaborate it.\n"
        )
        out.extend(f"  {path}:{line}:{column} module '{name}'\n" for name, path, line, column in limits.unelaborated_modules)
    if limits.capped_modules:
        out.append(
            f"\nModules past the body cap ({len(limits.capped_modules)}): the module has more than "
            f"{width_walker._MAX_BODIES_PER_MODULE} distinct parameter assignments. The widths recorded inside it come from the first "
            "assignments walked and may be incomplete; width checks that depend on them are skipped there and in modules that take "
            "parameter values from it.\n"
        )
        out.extend(f"  {path}:{line}:{column} module '{name}'\n" for name, path, line, column in limits.capped_modules)
    if limits.skipped_places:
        modules = {(module, path) for module, path, _ in limits.skipped_places}
        out.append(
            f"\nPlaces not checked ({len(limits.skipped_places)} in {len(modules)} {_plural(len(modules), 'module')}): no elaborated "
            "instance holds them, usually because they sit in a generate branch the parameter values switch off. The language does not "
            "elaborate such a branch, so no finding is made inside it.\n"
        )
        out.extend(f"  {path}:{line} module '{module}'\n" for module, path, line in limits.skipped_places)
    if limits.outside_places:
        files = {path for path, _ in limits.outside_places}
        out.append(
            f"\nPlaces outside any module ({len(limits.outside_places)} in {len(files)} {_plural(len(files), 'file')}): they sit in a "
            "package, an interface or a class, so no instance of a module can judge them. The rules that judge each instance do not "
            "check them.\n"
        )
        out.extend(f"  {path}:{line}\n" for path, line in limits.outside_places)
    return "".join(out)


def _counted(count: int, noun: str, what: str) -> str:
    return f"{count} {_plural(count, noun)} {what}" if count else ""


def _plural(count: int, word: str) -> str:
    return word if count == 1 else f"{word}s"
