"""Counts how often a named function of the analysis runs during one call, for the pass-count tests.

A count does not depend on the speed of the machine, so a pass that starts to run twice, or a walk that is repeated,
shows as a changed number in the same way on every machine. A function is named `"<file>:<function>"` for a function
of this package (`"width_walker.py:_walk"`) or `"slang:<method>"` for a method of the parser library
(`"slang:fromFile"`).
"""
from __future__ import annotations

import builtins
import cProfile
import pstats
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType

_SLANG_PREFIX = "<built-in method pyslang."


def count_calls(run: Callable[[], object], names: list[str]) -> dict[str, int]:
    """Run `run()` once and return how often each of `names` was called (0 for a name that never ran)."""
    profile = cProfile.Profile()
    profile.enable()
    try:
        run()
    finally:
        profile.disable()
    counts = dict.fromkeys(names, 0)
    for (file_name, _line, function), stats in pstats.Stats(profile).stats.items():
        call_count = stats[1]
        for name in names:
            owner, _, wanted = name.partition(":")
            if owner == "slang":
                matched = function == f"{_SLANG_PREFIX}{wanted}>"
            else:
                matched = function == wanted and Path(file_name).name == owner
            if matched:
                counts[name] += call_count
    return counts


def count_calls_made_by(run: Callable[[], object], callee: str, callers: list[str]) -> int:
    """Run `run()` once and return how often `callee` was called from any of the functions named in `callers`.

    A function that every walk of the analysis calls (the visited-set check of a climb) is also called by walks the
    count is not about; naming the functions whose climbs are counted keeps the others out of it."""
    profile = cProfile.Profile()
    profile.enable()
    try:
        run()
    finally:
        profile.disable()
    wanted_callee_file, _, wanted_callee = callee.partition(":")
    wanted_callers = {tuple(name.partition(":")[::2]) for name in callers}
    total = 0
    for (file_name, _line, function), stats in pstats.Stats(profile).stats.items():
        if function != wanted_callee or Path(file_name).name != wanted_callee_file:
            continue
        for (caller_file, _caller_line, caller_function), caller_stats in stats[4].items():
            if (Path(caller_file).name, caller_function) in wanted_callers:
                total += caller_stats[0]
    return total


def count_items_scanned(run: Callable[[], object], module: ModuleType, name: str = "enumerate") -> int:
    """Run `run()` once and return how many items the iterables made by `name` in `module` handed out.

    `count_calls` counts calls, so a scan that happens inside one function (a generator expression over a list, one
    `enumerate` per call) is invisible to it: the call count stays the same while the scan grows. Here the name
    that makes the iterable (`enumerate` by default, or a module-level function) is replaced, in that module only, by
    a wrapper that counts each item the loop takes, and put back when the run ends. Only the work through that name
    in that module is counted, and the count is the same on every machine."""
    real = getattr(module, name, None) or getattr(builtins, name)
    taken = 0

    def counting(*args: object, **kwargs: object) -> Iterator[object]:
        nonlocal taken
        for item in real(*args, **kwargs):
            taken += 1
            yield item

    had_own = name in vars(module)
    setattr(module, name, counting)
    try:
        run()
    finally:
        if had_own:
            setattr(module, name, real)
        else:
            delattr(module, name)
    return taken
