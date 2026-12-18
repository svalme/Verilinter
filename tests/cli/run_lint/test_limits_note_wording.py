"""The normal-run limits note, pinned for every combination of its four parts in singular and plural form.

The note has four optional parts (modules with no elaborated instance, modules past the body cap, modules with code no instance
elaborates, files with code outside any module), so there are 15 combinations and 30 lines in all. The golden table makes any
wording change a visible diff; the property checks hold for every combination whatever the wording is.
"""
from __future__ import annotations

import itertools
import re

import pytest

from src.pkg.elaboration.limits_report import AnalysisLimits, limits_note
from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason

# (unelaborated, past the body cap, unelaborated code, outside modules), the count of each kind, the line the run writes
GOLDEN: list[tuple[tuple[int, int, int, int], int, str]] = [
    ((0, 0, 0, 1), 1, 'note: instance checks skipped code outside modules in 1 file; run --report limits for details'),
    ((0, 0, 1, 0), 1, 'note: instance checks skipped unelaborated code in 1 module; run --report limits for details'),
    ((0, 0, 1, 1), 1, 'note: instance checks skipped unelaborated code in 1 module and code outside modules in 1 file; run --report limits for details'),
    ((0, 1, 0, 0), 1, 'note: instance checks skipped part of 1 module past the body cap; run --report limits for details'),
    ((0, 1, 0, 1), 1, 'note: instance checks skipped part of 1 module past the body cap and code outside modules in 1 file; run --report limits for details'),
    ((0, 1, 1, 0), 1, 'note: instance checks skipped part of 1 module past the body cap and unelaborated code in 1 module; run --report limits for details'),
    ((0, 1, 1, 1), 1, 'note: instance checks skipped part of 1 module past the body cap, unelaborated code in 1 module, and code outside modules in 1 file; run --report limits for details'),
    ((1, 0, 0, 0), 1, 'note: instance checks skipped 1 unelaborated module; run --report limits for details'),
    ((1, 0, 0, 1), 1, 'note: instance checks skipped 1 unelaborated module and code outside modules in 1 file; run --report limits for details'),
    ((1, 0, 1, 0), 1, 'note: instance checks skipped 1 unelaborated module and unelaborated code in 1 module; run --report limits for details'),
    ((1, 0, 1, 1), 1, 'note: instance checks skipped 1 unelaborated module, unelaborated code in 1 module, and code outside modules in 1 file; run --report limits for details'),
    ((1, 1, 0, 0), 1, 'note: instance checks skipped 1 unelaborated module and part of 1 module past the body cap; run --report limits for details'),
    ((1, 1, 0, 1), 1, 'note: instance checks skipped 1 unelaborated module, part of 1 module past the body cap, and code outside modules in 1 file; run --report limits for details'),
    ((1, 1, 1, 0), 1, 'note: instance checks skipped 1 unelaborated module, part of 1 module past the body cap, and unelaborated code in 1 module; run --report limits for details'),
    ((1, 1, 1, 1), 1, 'note: instance checks skipped 1 unelaborated module, part of 1 module past the body cap, unelaborated code in 1 module, and code outside modules in 1 file; run --report limits for details'),
    ((0, 0, 0, 1), 2, 'note: instance checks skipped code outside modules in 2 files; run --report limits for details'),
    ((0, 0, 1, 0), 2, 'note: instance checks skipped unelaborated code in 2 modules; run --report limits for details'),
    ((0, 0, 1, 1), 2, 'note: instance checks skipped unelaborated code in 2 modules and code outside modules in 2 files; run --report limits for details'),
    ((0, 1, 0, 0), 2, 'note: instance checks skipped part of 2 modules past the body cap; run --report limits for details'),
    ((0, 1, 0, 1), 2, 'note: instance checks skipped part of 2 modules past the body cap and code outside modules in 2 files; run --report limits for details'),
    ((0, 1, 1, 0), 2, 'note: instance checks skipped part of 2 modules past the body cap and unelaborated code in 2 modules; run --report limits for details'),
    ((0, 1, 1, 1), 2, 'note: instance checks skipped part of 2 modules past the body cap, unelaborated code in 2 modules, and code outside modules in 2 files; run --report limits for details'),
    ((1, 0, 0, 0), 2, 'note: instance checks skipped 2 unelaborated modules; run --report limits for details'),
    ((1, 0, 0, 1), 2, 'note: instance checks skipped 2 unelaborated modules and code outside modules in 2 files; run --report limits for details'),
    ((1, 0, 1, 0), 2, 'note: instance checks skipped 2 unelaborated modules and unelaborated code in 2 modules; run --report limits for details'),
    ((1, 0, 1, 1), 2, 'note: instance checks skipped 2 unelaborated modules, unelaborated code in 2 modules, and code outside modules in 2 files; run --report limits for details'),
    ((1, 1, 0, 0), 2, 'note: instance checks skipped 2 unelaborated modules and part of 2 modules past the body cap; run --report limits for details'),
    ((1, 1, 0, 1), 2, 'note: instance checks skipped 2 unelaborated modules, part of 2 modules past the body cap, and code outside modules in 2 files; run --report limits for details'),
    ((1, 1, 1, 0), 2, 'note: instance checks skipped 2 unelaborated modules, part of 2 modules past the body cap, and unelaborated code in 2 modules; run --report limits for details'),
    ((1, 1, 1, 1), 2, 'note: instance checks skipped 2 unelaborated modules, part of 2 modules past the body cap, unelaborated code in 2 modules, and code outside modules in 2 files; run --report limits for details'),
]

COMMON_LENGTH_CAP = 160  # for a note of at most two parts; a note of three or four parts is longer and unlikely in practice


def _limits(mask: tuple[int, ...], count: int) -> AnalysisLimits:
    """Limits with `count` entries of each kind in `mask` and three places for each module or file, so that a place count
    in the note could not pass for a module or file count."""
    unelaborated, capped, with_gaps, outside = (bool(flag) for flag in mask)
    return AnalysisLimits(
        tuple((f"u{i}", "a.sv", 1, 1, ConstantUnknownReason.NO_INSTANCE) for i in range(count)) if unelaborated else (),
        tuple((f"c{i}", "a.sv", 1, 1) for i in range(count)) if capped else (),
        tuple((f"s{i}", "a.sv", line) for i in range(count) for line in (1, 2, 3)) if with_gaps else (),
        tuple((f"o{i}.sv", line) for i in range(count) for line in (1, 2, 3)) if outside else (),
    )


def _all_notes() -> list[tuple[tuple[int, ...], int, str]]:
    return [
        (mask, count, limits_note(_limits(mask, count)))
        for count in (1, 2)
        for mask in itertools.product((0, 1), repeat=4)
        if any(mask)
    ]


def test_the_thirty_lines_are_the_golden_table() -> None:
    assert [(mask, count, note.rstrip("\n")) for mask, count, note in _all_notes()] == GOLDEN


def test_no_gap_gives_no_note() -> None:
    assert limits_note(AnalysisLimits()) == ""


@pytest.mark.parametrize("mask,count,note", _all_notes(), ids=lambda value: str(value)[:40])
def test_each_note_is_one_line(mask: tuple[int, ...], count: int, note: str) -> None:
    assert note.endswith("\n") and note.count("\n") == 1


@pytest.mark.parametrize("mask,count,note", _all_notes(), ids=lambda value: str(value)[:40])
def test_each_note_counts_modules_and_files_never_places(mask: tuple[int, ...], count: int, note: str) -> None:
    assert set(re.findall(r"\d+", note)) == {str(count)}


@pytest.mark.parametrize("mask,count,note", _all_notes(), ids=lambda value: str(value)[:40])
def test_a_singular_count_never_takes_a_plural_noun(mask: tuple[int, ...], count: int, note: str) -> None:
    assert (re.search(r"\b1 (modules|files)\b", note) is None) if count == 1 else (re.search(r"\b2 (module|file)\b", note) is None)


@pytest.mark.parametrize("mask,count,note", [item for item in _all_notes() if sum(item[0]) <= 2], ids=lambda value: str(value)[:40])
def test_a_note_of_at_most_two_parts_stays_under_the_length_cap(mask: tuple[int, ...], count: int, note: str) -> None:
    assert len(note.rstrip("\n")) <= COMMON_LENGTH_CAP
