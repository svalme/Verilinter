"""The normal-run limits note, pinned for every combination of its five parts in singular and plural form.

The note has five optional parts (modules with no elaborated instance, modules at the per-module parameter limit, modules with a
generate loop past the expansion limit, modules with inactive branches, files with code outside any module), so there are 31
combinations and 62 notes in all. The golden table makes any wording change a visible diff; the property checks hold for every
combination whatever the wording is, and forbid the internal terms the output guide rules out.
"""
from __future__ import annotations

import itertools
import re

import pytest

from src.pkg.cli.limits_text import limits_note
from src.pkg.elaboration.limits.analysis_limits import AnalysisLimits
from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason

# (unelaborated, parameter limit, generate-loop limit, inactive branches, outside modules), the count of each kind, the line the run writes
GOLDEN: list[tuple[tuple[int, int, int, int, int], int, str]] = [
    ((0, 0, 0, 0, 1), 1, 'note: checks skipped for code outside modules in 1 file; run --report limits for details'),
    ((0, 0, 0, 1, 0), 1, 'note: checks skipped for inactive branches in 1 module; run --report limits for details'),
    ((0, 0, 0, 1, 1), 1, 'note: checks skipped for inactive branches in 1 module and code outside modules in 1 file;\n      run --report limits for details'),
    ((0, 0, 1, 0, 0), 1, 'note: checks skipped for generate loops in 1 module (expansion limit); run --report limits for details'),
    ((0, 0, 1, 0, 1), 1, 'note: checks skipped for generate loops in 1 module (expansion limit) and code outside modules in 1 file;\n      run --report limits for details'),
    ((0, 0, 1, 1, 0), 1, 'note: checks skipped for generate loops in 1 module (expansion limit) and inactive branches in 1 module;\n      run --report limits for details'),
    ((0, 0, 1, 1, 1), 1, 'note: checks skipped for generate loops in 1 module (expansion limit), inactive branches in 1 module, and code outside\n      modules in 1 file; run --report limits for details'),
    ((0, 1, 0, 0, 0), 1, 'note: checks skipped for parameter combinations in 1 module (per-module limit); run --report limits for details'),
    ((0, 1, 0, 0, 1), 1, 'note: checks skipped for parameter combinations in 1 module (per-module limit) and code outside modules in 1 file;\n      run --report limits for details'),
    ((0, 1, 0, 1, 0), 1, 'note: checks skipped for parameter combinations in 1 module (per-module limit) and inactive branches in 1 module;\n      run --report limits for details'),
    ((0, 1, 0, 1, 1), 1, 'note: checks skipped for parameter combinations in 1 module (per-module limit), inactive branches in 1 module, and code\n      outside modules in 1 file; run --report limits for details'),
    ((0, 1, 1, 0, 0), 1, 'note: checks skipped for parameter combinations in 1 module (per-module limit) and generate loops in 1 module (expansion\n      limit); run --report limits for details'),
    ((0, 1, 1, 0, 1), 1, 'note: checks skipped for parameter combinations in 1 module (per-module limit), generate loops in 1 module (expansion\n      limit), and code outside modules in 1 file; run --report limits for details'),
    ((0, 1, 1, 1, 0), 1, 'note: checks skipped for parameter combinations in 1 module (per-module limit), generate loops in 1 module (expansion\n      limit), and inactive branches in 1 module; run --report limits for details'),
    ((0, 1, 1, 1, 1), 1, 'note: checks skipped for parameter combinations in 1 module (per-module limit), generate loops in 1 module (expansion\n      limit), inactive branches in 1 module, and code outside modules in 1 file; run --report limits for details'),
    ((1, 0, 0, 0, 0), 1, 'note: checks skipped for 1 unelaborated module; run --report limits for details'),
    ((1, 0, 0, 0, 1), 1, 'note: checks skipped for 1 unelaborated module and code outside modules in 1 file; run --report limits for details'),
    ((1, 0, 0, 1, 0), 1, 'note: checks skipped for 1 unelaborated module and inactive branches in 1 module; run --report limits for details'),
    ((1, 0, 0, 1, 1), 1, 'note: checks skipped for 1 unelaborated module, inactive branches in 1 module, and code outside modules in 1 file;\n      run --report limits for details'),
    ((1, 0, 1, 0, 0), 1, 'note: checks skipped for 1 unelaborated module and generate loops in 1 module (expansion limit);\n      run --report limits for details'),
    ((1, 0, 1, 0, 1), 1, 'note: checks skipped for 1 unelaborated module, generate loops in 1 module (expansion limit), and code outside modules\n      in 1 file; run --report limits for details'),
    ((1, 0, 1, 1, 0), 1, 'note: checks skipped for 1 unelaborated module, generate loops in 1 module (expansion limit), and inactive branches in\n      1 module; run --report limits for details'),
    ((1, 0, 1, 1, 1), 1, 'note: checks skipped for 1 unelaborated module, generate loops in 1 module (expansion limit), inactive branches in\n      1 module, and code outside modules in 1 file; run --report limits for details'),
    ((1, 1, 0, 0, 0), 1, 'note: checks skipped for 1 unelaborated module and parameter combinations in 1 module (per-module limit);\n      run --report limits for details'),
    ((1, 1, 0, 0, 1), 1, 'note: checks skipped for 1 unelaborated module, parameter combinations in 1 module (per-module limit), and code outside\n      modules in 1 file; run --report limits for details'),
    ((1, 1, 0, 1, 0), 1, 'note: checks skipped for 1 unelaborated module, parameter combinations in 1 module (per-module limit), and inactive\n      branches in 1 module; run --report limits for details'),
    ((1, 1, 0, 1, 1), 1, 'note: checks skipped for 1 unelaborated module, parameter combinations in 1 module (per-module limit), inactive branches\n      in 1 module, and code outside modules in 1 file; run --report limits for details'),
    ((1, 1, 1, 0, 0), 1, 'note: checks skipped for 1 unelaborated module, parameter combinations in 1 module (per-module limit), and generate\n      loops in 1 module (expansion limit); run --report limits for details'),
    ((1, 1, 1, 0, 1), 1, 'note: checks skipped for 1 unelaborated module, parameter combinations in 1 module (per-module limit), generate loops in\n      1 module (expansion limit), and code outside modules in 1 file; run --report limits for details'),
    ((1, 1, 1, 1, 0), 1, 'note: checks skipped for 1 unelaborated module, parameter combinations in 1 module (per-module limit), generate loops in\n      1 module (expansion limit), and inactive branches in 1 module; run --report limits for details'),
    ((1, 1, 1, 1, 1), 1, 'note: checks skipped for 1 unelaborated module, parameter combinations in 1 module (per-module limit), generate loops in\n      1 module (expansion limit), inactive branches in 1 module, and code outside modules in 1 file;\n      run --report limits for details'),
    ((0, 0, 0, 0, 1), 2, 'note: checks skipped for code outside modules in 2 files; run --report limits for details'),
    ((0, 0, 0, 1, 0), 2, 'note: checks skipped for inactive branches in 2 modules; run --report limits for details'),
    ((0, 0, 0, 1, 1), 2, 'note: checks skipped for inactive branches in 2 modules and code outside modules in 2 files;\n      run --report limits for details'),
    ((0, 0, 1, 0, 0), 2, 'note: checks skipped for generate loops in 2 modules (expansion limit); run --report limits for details'),
    ((0, 0, 1, 0, 1), 2, 'note: checks skipped for generate loops in 2 modules (expansion limit) and code outside modules in 2 files;\n      run --report limits for details'),
    ((0, 0, 1, 1, 0), 2, 'note: checks skipped for generate loops in 2 modules (expansion limit) and inactive branches in 2 modules;\n      run --report limits for details'),
    ((0, 0, 1, 1, 1), 2, 'note: checks skipped for generate loops in 2 modules (expansion limit), inactive branches in 2 modules, and code outside\n      modules in 2 files; run --report limits for details'),
    ((0, 1, 0, 0, 0), 2, 'note: checks skipped for parameter combinations in 2 modules (per-module limit); run --report limits for details'),
    ((0, 1, 0, 0, 1), 2, 'note: checks skipped for parameter combinations in 2 modules (per-module limit) and code outside modules in 2 files;\n      run --report limits for details'),
    ((0, 1, 0, 1, 0), 2, 'note: checks skipped for parameter combinations in 2 modules (per-module limit) and inactive branches in 2 modules;\n      run --report limits for details'),
    ((0, 1, 0, 1, 1), 2, 'note: checks skipped for parameter combinations in 2 modules (per-module limit), inactive branches in 2 modules, and\n      code outside modules in 2 files; run --report limits for details'),
    ((0, 1, 1, 0, 0), 2, 'note: checks skipped for parameter combinations in 2 modules (per-module limit) and generate loops in 2 modules\n      (expansion limit); run --report limits for details'),
    ((0, 1, 1, 0, 1), 2, 'note: checks skipped for parameter combinations in 2 modules (per-module limit), generate loops in 2 modules (expansion\n      limit), and code outside modules in 2 files; run --report limits for details'),
    ((0, 1, 1, 1, 0), 2, 'note: checks skipped for parameter combinations in 2 modules (per-module limit), generate loops in 2 modules (expansion\n      limit), and inactive branches in 2 modules; run --report limits for details'),
    ((0, 1, 1, 1, 1), 2, 'note: checks skipped for parameter combinations in 2 modules (per-module limit), generate loops in 2 modules (expansion\n      limit), inactive branches in 2 modules, and code outside modules in 2 files; run --report limits for details'),
    ((1, 0, 0, 0, 0), 2, 'note: checks skipped for 2 unelaborated modules; run --report limits for details'),
    ((1, 0, 0, 0, 1), 2, 'note: checks skipped for 2 unelaborated modules and code outside modules in 2 files; run --report limits for details'),
    ((1, 0, 0, 1, 0), 2, 'note: checks skipped for 2 unelaborated modules and inactive branches in 2 modules; run --report limits for details'),
    ((1, 0, 0, 1, 1), 2, 'note: checks skipped for 2 unelaborated modules, inactive branches in 2 modules, and code outside modules in 2 files;\n      run --report limits for details'),
    ((1, 0, 1, 0, 0), 2, 'note: checks skipped for 2 unelaborated modules and generate loops in 2 modules (expansion limit);\n      run --report limits for details'),
    ((1, 0, 1, 0, 1), 2, 'note: checks skipped for 2 unelaborated modules, generate loops in 2 modules (expansion limit), and code outside modules\n      in 2 files; run --report limits for details'),
    ((1, 0, 1, 1, 0), 2, 'note: checks skipped for 2 unelaborated modules, generate loops in 2 modules (expansion limit), and inactive branches in\n      2 modules; run --report limits for details'),
    ((1, 0, 1, 1, 1), 2, 'note: checks skipped for 2 unelaborated modules, generate loops in 2 modules (expansion limit), inactive branches in\n      2 modules, and code outside modules in 2 files; run --report limits for details'),
    ((1, 1, 0, 0, 0), 2, 'note: checks skipped for 2 unelaborated modules and parameter combinations in 2 modules (per-module limit);\n      run --report limits for details'),
    ((1, 1, 0, 0, 1), 2, 'note: checks skipped for 2 unelaborated modules, parameter combinations in 2 modules (per-module limit), and code\n      outside modules in 2 files; run --report limits for details'),
    ((1, 1, 0, 1, 0), 2, 'note: checks skipped for 2 unelaborated modules, parameter combinations in 2 modules (per-module limit), and inactive\n      branches in 2 modules; run --report limits for details'),
    ((1, 1, 0, 1, 1), 2, 'note: checks skipped for 2 unelaborated modules, parameter combinations in 2 modules (per-module limit), inactive\n      branches in 2 modules, and code outside modules in 2 files; run --report limits for details'),
    ((1, 1, 1, 0, 0), 2, 'note: checks skipped for 2 unelaborated modules, parameter combinations in 2 modules (per-module limit), and generate\n      loops in 2 modules (expansion limit); run --report limits for details'),
    ((1, 1, 1, 0, 1), 2, 'note: checks skipped for 2 unelaborated modules, parameter combinations in 2 modules (per-module limit), generate loops\n      in 2 modules (expansion limit), and code outside modules in 2 files; run --report limits for details'),
    ((1, 1, 1, 1, 0), 2, 'note: checks skipped for 2 unelaborated modules, parameter combinations in 2 modules (per-module limit), generate loops\n      in 2 modules (expansion limit), and inactive branches in 2 modules; run --report limits for details'),
    ((1, 1, 1, 1, 1), 2, 'note: checks skipped for 2 unelaborated modules, parameter combinations in 2 modules (per-module limit), generate loops\n      in 2 modules (expansion limit), inactive branches in 2 modules, and code outside modules in 2 files;\n      run --report limits for details'),
]

LINE_WIDTH = 120  # no line of a note is longer; a longer note continues on indented lines


def _limits(mask: tuple[int, ...], count: int) -> AnalysisLimits:
    """Limits with `count` entries of each kind in `mask` and three places for each module or file, so that a place count
    in the note could not pass for a module or file count."""
    unelaborated, capped, loops, with_gaps, outside = (bool(flag) for flag in mask)
    return AnalysisLimits(
        tuple((f"u{i}", "a.sv", 1, 1, ConstantUnknownReason.NO_INSTANCE) for i in range(count)) if unelaborated else (),
        tuple((f"c{i}", "a.sv", 1, 1) for i in range(count)) if capped else (),
        tuple((f"l{i}", "a.sv", 1, 1) for i in range(count)) if loops else (),
        tuple((f"s{i}", "a.sv", line) for i in range(count) for line in (1, 2, 3)) if with_gaps else (),
        tuple((f"o{i}.sv", line) for i in range(count) for line in (1, 2, 3)) if outside else (),
    )


def _all_notes() -> list[tuple[tuple[int, ...], int, str]]:
    return [
        (mask, count, limits_note(_limits(mask, count)))
        for count in (1, 2)
        for mask in itertools.product((0, 1), repeat=5)
        if any(mask)
    ]


def test_the_sixty_two_notes_are_the_golden_table() -> None:
    assert [(mask, count, note.rstrip("\n")) for mask, count, note in _all_notes()] == GOLDEN


def test_no_gap_gives_no_note() -> None:
    assert limits_note(AnalysisLimits()) == ""


@pytest.mark.parametrize("mask,count,note", _all_notes(), ids=lambda value: str(value)[:40])
def test_each_note_starts_with_its_label_and_continues_indented(mask: tuple[int, ...], count: int, note: str) -> None:
    lines = note.rstrip("\n").split("\n")
    assert note.endswith("\n") and lines[0].startswith("note: ")
    assert all(line.startswith(" " * len("note: ")) and not line.startswith(" " * (len("note: ") + 1)) for line in lines[1:])


@pytest.mark.parametrize("mask,count,note", _all_notes(), ids=lambda value: str(value)[:40])
def test_each_note_counts_modules_and_files_never_places(mask: tuple[int, ...], count: int, note: str) -> None:
    assert set(re.findall(r"\d+", note)) == {str(count)}


@pytest.mark.parametrize("mask,count,note", _all_notes(), ids=lambda value: str(value)[:40])
def test_a_singular_count_never_takes_a_plural_noun(mask: tuple[int, ...], count: int, note: str) -> None:
    assert (re.search(r"\b1 (modules|files)\b", note) is None) if count == 1 else (re.search(r"\b2 (module|file)\b", note) is None)


@pytest.mark.parametrize("mask,count,note", _all_notes(), ids=lambda value: str(value)[:40])
def test_no_line_is_wider_than_the_line_width(mask: tuple[int, ...], count: int, note: str) -> None:
    assert max(len(line) for line in note.split("\n")) <= LINE_WIDTH


@pytest.mark.parametrize("mask,count,note", _all_notes(), ids=lambda value: str(value)[:40])
def test_a_line_break_never_separates_a_count_from_its_noun_or_splits_the_pointer(mask: tuple[int, ...], count: int, note: str) -> None:
    assert re.search(r"\d\n", note) is None
    assert "run --report limits for details" in note.replace("\n      ", " ").replace("\n", " ") and "run\n" not in note


LEAD_IN = "note: checks skipped for "


@pytest.mark.parametrize("mask,count,note", _all_notes(), ids=lambda value: str(value)[:40])
def test_the_lead_in_names_no_kind_of_check(mask: tuple[int, ...], count: int, note: str) -> None:
    """The parts differ in which checks they affect (checks of each instance, checks of drivers), so the lead-in names none."""
    assert note.startswith(LEAD_IN)
    assert not [word for word in ("instance", "driver") if word in LEAD_IN]


FORBIDDEN_TERMS = ("body cap", "bindings", "capped", "Stage 2", "walker")


@pytest.mark.parametrize("mask,count,note", _all_notes(), ids=lambda value: str(value)[:40])
def test_no_note_uses_an_internal_term(mask: tuple[int, ...], count: int, note: str) -> None:
    assert not [term for term in FORBIDDEN_TERMS if term in note]


@pytest.mark.parametrize("mask,count,note", _all_notes(), ids=lambda value: str(value)[:40])
def test_no_part_of_a_note_repeats_a_phrase_of_another(mask: tuple[int, ...], count: int, note: str) -> None:
    text = " ".join(note.split())
    qualifiers = re.findall(r"\(([a-z-]+ limit)\)", text)
    assert len(qualifiers) == len(set(qualifiers))
    heads = [head for head in ("unelaborated", "parameter combinations", "generate loops", "inactive branches", "code outside modules") if head in text]
    assert all(text.count(head) == 1 for head in heads)

