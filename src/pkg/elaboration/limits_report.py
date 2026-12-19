"""What the analysis could not check, as one report apart from the findings.

Five kinds of gap are collected from the judgments of the whole file set and the symbols of the files:

- a module the design does not elaborate at all (every instantiation of it sits in a generate branch the parameter values switch
  off, or in a module that is itself not elaborated, or a parameter has no default and nothing instantiates the module),
- a module that has more distinct parameter assignments than the walk covers (the widths recorded inside it may be incomplete),
- a module in which a generate loop ran past a limit and a write to an array was left with an unknown part,
- a place (a statement or expression) in an elaborated module that no instance holds, because it sits in a generate branch the
  parameter values switch off,
- a place outside every module (in a package, an interface or a class), which no instance of a module could judge.

None of them is a finding: they say what the rules that judge each instance skipped, not that the code is wrong. They are not in
the diagnostics, so they never mix with the errors and warnings and never change the exit code. `--report limits` prints them, and a
normal run writes one line saying how many there are.
"""
from __future__ import annotations

import textwrap
from dataclasses import dataclass

from . import width_walker
from .not_elaborated_modules import NotElaborated
from ..vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from ..vocabulary.runs.generate_loop_limits import COMBINATION_LIMIT, ITERATION_LIMIT
from .skipped_places import PlaceOutsideModule, SkippedPlace



CappedModule = tuple[str, str, int, int]  # the module's name, the file spelled as the user gave it, and the line and column it starts at


@dataclass(frozen=True)
class AnalysisLimits:
    """The gaps of one run, with files spelled as the user gave them and every list in a fixed order."""

    unelaborated_modules: tuple[NotElaborated, ...] = ()
    capped_modules: tuple[CappedModule, ...] = ()
    capped_loops: tuple[CappedModule, ...] = ()
    skipped_places: tuple[SkippedPlace, ...] = ()
    outside_places: tuple[PlaceOutsideModule, ...] = ()

    @property
    def empty(self) -> bool:
        return not (
            self.unelaborated_modules or self.capped_modules or self.capped_loops or self.skipped_places or self.outside_places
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


NOTE_WIDTH = 120  # the columns of the note: a longer one continues on the next line, indented under its text
_GLUE = " "  # keeps a count with its noun on one line while the note is wrapped; it is written as a plain space


def limits_note(limits: AnalysisLimits) -> str:
    """The note of a normal run, or nothing when there is no gap. It counts modules and files, the units a reader can act on;
    the places themselves are in the report. A note longer than `NOTE_WIDTH` continues on indented lines."""
    if limits.empty:
        return ""
    modules_with_gaps = {(module, path) for module, path, _ in limits.skipped_places}
    files_outside = {path for path, _ in limits.outside_places}
    parts = [
        text
        for text in (
            _unit(len(limits.unelaborated_modules), "{count}\xa0unelaborated {noun}", "module"),
            _unit(len(limits.capped_modules), "parameter combinations in {count_noun} (per-module limit)", "module"),
            _unit(len(limits.capped_loops), "generate loops in {count_noun} (expansion limit)", "module"),
            _unit(len(modules_with_gaps), "inactive branches in {count_noun}", "module"),
            _unit(len(files_outside), "code outside modules in {count_noun}", "file"),
        )
        if text
    ]
    pointer = _GLUE.join("run --report limits for details".split())  # the pointer is never split across lines
    text = f"note: instance checks skipped {_joined(parts)}; {pointer}"
    wrapped = textwrap.fill(text, width=NOTE_WIDTH, subsequent_indent=" " * len("note: "), break_on_hyphens=False)
    return wrapped.replace(_GLUE, " ") + "\n"


_NOT_ELABORATED_CAUSE = {
    ConstantUnknownReason.NO_ELABORATED_INSTANCE: "instantiated only in places no instance elaborates",
    ConstantUnknownReason.NO_INSTANCE: "a parameter has no default and nothing instantiates the module",
}


def _unit(count: int, template: str, noun: str) -> str:
    plural = _plural(count, noun)
    return template.format(count=count, noun=plural, count_noun=f"{count}{_GLUE}{plural}") if count else ""


def _joined(parts: list[str]) -> str:
    """The parts as a list in words: "a", "a and b", "a, b, and c"."""
    if len(parts) <= 2:
        return " and ".join(parts)
    return ", ".join(parts[:-1]) + ", and " + parts[-1]


def render_limits_report(limits: AnalysisLimits) -> str:
    """The text of `--report limits`."""
    if limits.empty:
        return "No analysis limits: every module and place the rules judge per instance was elaborated.\n"
    out = [
        "Analysis limits: what the rules that judge each instance did not check. These are not findings and say nothing about the code.\n"
    ]
    if limits.unelaborated_modules:
        out.append(
            f"\nModules with no elaborated instance ({len(limits.unelaborated_modules)}): the design elaborates no instance of them, so "
            "the rules that judge each instance did not check them. A different parameter value or top module may elaborate them.\n"
        )
        out.extend(
            f"  {path}:{line}:{column} module '{name}' ({_NOT_ELABORATED_CAUSE[reason]})\n"
            for name, path, line, column, reason in limits.unelaborated_modules
        )
    if limits.capped_modules:
        out.append(
            f"\nModules at the per-module parameter limit ({len(limits.capped_modules)}): the module has more than "
            f"{width_walker._MAX_BODIES_PER_MODULE} distinct parameter assignments. The widths recorded inside it come from the first "
            "assignments walked and may be incomplete; width checks that depend on them are skipped there and in modules that take "
            "parameter values from it.\n"
        )
        out.extend(f"  {path}:{line}:{column} module '{name}'\n" for name, path, line, column in limits.capped_modules)
    if limits.capped_loops:
        out.append(
            f"\nModules with generate loops past the expansion limit ({len(limits.capped_loops)}): a generate loop runs more than "
            f"{ITERATION_LIMIT} times, or the loops around one statement together take more than {COMBINATION_LIMIT} values, so the "
            "values of the loop variable are not listed. A write whose index uses that variable is not compared with other writes to "
            "the same array, so a conflict between them is not reported.\n"
        )
        out.extend(f"  {path}:{line}:{column} module '{name}'\n" for name, path, line, column in limits.capped_loops)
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


def _plural(count: int, word: str) -> str:
    return word if count == 1 else f"{word}s"
