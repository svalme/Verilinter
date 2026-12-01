"""Counts how often a named function of the analysis runs during one call, for the pass-count tests.

A count does not depend on the speed of the machine, so a pass that starts to run twice, or a walk that is repeated,
shows as a changed number in the same way on every machine. A function is named `"<file>:<function>"` for a function
of this package (`"elaborated_widths.py:_walk"`) or `"slang:<method>"` for a method of the parser library
(`"slang:fromFile"`).
"""
from __future__ import annotations

import cProfile
import pstats
from collections.abc import Callable
from pathlib import Path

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
