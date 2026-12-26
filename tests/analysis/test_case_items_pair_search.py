"""The search for equal and overlapping case items gives the answer of a comparison of every pair of items.

The search keeps one table of the values and compares only the items that hold a wildcard bit or a range. The reference below is
the comparison of every item with every earlier item, and the two must agree on every list of items."""
from __future__ import annotations

import random

import pytest

from src.pkg.analysis.case_coverage.case_bit_patterns import Pattern
from src.pkg.analysis.case_coverage.case_items_judgment import (
    _WILDCARDS,
    Resolved,
    ValueRange,
    _duplicate_and_overlapping,
    _overlap,
)
from src.pkg.vocabulary.expressions.case_bit import CaseBit
from src.pkg.vocabulary.expressions.case_style import CaseStyle


def _every_pair(resolved: list[Resolved], wildcards: frozenset[CaseBit]) -> tuple[bool, bool]:
    duplicate = overlapping = False
    for index, later in enumerate(resolved):
        for earlier in resolved[:index]:
            ranges = isinstance(earlier, ValueRange) or isinstance(later, ValueRange)
            same = earlier == later if ranges else _padded_equal(earlier, later)
            if same:
                duplicate = overlapping = True
            elif _overlap(earlier, later, wildcards):
                overlapping = True
    return duplicate, overlapping


def _padded_equal(first: Resolved, second: Resolved) -> bool:
    width = max(first.width, second.width)
    return first.padded(width) == second.padded(width)


def _random_item(rng: random.Random, alphabet: str) -> Resolved:
    if rng.random() < 0.2:
        low = rng.randrange(0, 12)
        return ValueRange(low, low + rng.randrange(0, 6))
    width = rng.randrange(1, 5)
    return Pattern(width, "".join(rng.choice(alphabet) for _ in range(width)))


@pytest.mark.parametrize("style", list(CaseStyle))
def test_the_search_agrees_with_the_comparison_of_every_pair(style: CaseStyle) -> None:
    wildcards = _WILDCARDS[style]
    rng = random.Random(7)
    for _ in range(600):
        items = [_random_item(rng, "01xz?") for _ in range(rng.randrange(0, 9))]
        assert _duplicate_and_overlapping(items, wildcards) == _every_pair(items, wildcards), (style, items)


def test_equal_values_of_different_widths_are_the_same_value() -> None:
    assert _duplicate_and_overlapping([Pattern(2, "01"), Pattern(4, "0001")], frozenset()) == (True, True)


def test_a_wildcard_item_is_compared_with_the_items_before_and_after_it() -> None:
    wildcards = _WILDCARDS[CaseStyle.CASEZ]
    assert _duplicate_and_overlapping([Pattern(3, "101"), Pattern(3, "1?1")], wildcards) == (False, True)
    assert _duplicate_and_overlapping([Pattern(3, "1?1"), Pattern(3, "101")], wildcards) == (False, True)
    assert _duplicate_and_overlapping([Pattern(3, "1?1"), Pattern(3, "000")], wildcards) == (False, False)
