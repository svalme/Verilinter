"""The judgment of a case items site in one instance: do two items match the same value, and are two items the same.

Each item is resolved to a bit pattern or a range of values: a literal keeps its pattern, a named or computed item takes the
value the instance gives it when every name it reads is a constant there, and a range takes the values of its bounds. An item with no value in the instance is left out
of the comparison, so the others are still compared. Nothing here reads a syntax tree or a scope.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...vocabulary.expressions.case_style import CaseStyle
from ..assignments.width_judgment import LeafFacts
from ..expressions.width_shape_constants import shape_constant
from .case_bit_patterns import Pattern, pattern_of_value, patterns_overlap
from .case_items import CaseItem, CaseItemsSite, PatternItem, RangeItem, ValueItem

_WILDCARDS = {CaseStyle.CASE: "", CaseStyle.CASEZ: "z?", CaseStyle.CASEX: "xz?", CaseStyle.INSIDE: "xz?"}
_ENUMERATE_LIMIT = 12  # wildcard bits of a pattern checked against a range value by value


@dataclass(frozen=True)
class CaseItemsJudgment:
    """What two items of the case do in one instance. `duplicate` says two items are the same value; `overlapping` says two
    items match a common value (a duplicate is one, and so are a wildcard that covers a value and ranges that meet)."""

    duplicate: bool
    overlapping: bool


Resolved = Pattern | tuple[int, int]  # a pattern, or the (low, high) values of a range


def judge_case_items(site: CaseItemsSite, facts: LeafFacts) -> CaseItemsJudgment | None:
    """The judgment of `site` where `facts` answers for its leaves, or None when fewer than two items have a value."""

    def constant_of(leaf):
        fact = facts(leaf)
        return None if fact is None else fact.constant

    resolved = [item for item in (_resolve(item, constant_of) for item in site.items) if item is not None]
    if len(resolved) < 2:
        return None
    wildcards = _WILDCARDS[site.style]
    duplicate = overlapping = False
    for index, later in enumerate(resolved):
        for earlier in resolved[:index]:
            if _same(earlier, later):
                duplicate = overlapping = True
            elif _overlap(earlier, later, wildcards):
                overlapping = True
    return CaseItemsJudgment(duplicate, overlapping)


def _resolve(item: CaseItem, constant_of) -> Resolved | None:
    if isinstance(item, PatternItem):
        return item.width, item.bits
    if isinstance(item, ValueItem):
        # an item that reads a runtime signal is a condition (`ENABLE && ready`), not a label with a value, even where the
        # compiler folds it (`0 && ready` is 0): only an item whose every name is a constant in the instance is compared
        if any(constant_of(name) is None for name in item.names):
            return None
        value = shape_constant(item.shape, constant_of)
        value = constant_of(item.text) if value is None else value
        return None if value is None else pattern_of_value(value)
    low, high = shape_constant(item.low, constant_of), shape_constant(item.high, constant_of)
    return None if low is None or high is None or low > high else (low, high)


def _is_range(item: Resolved) -> bool:
    return isinstance(item[1], int)


def _same(first: Resolved, second: Resolved) -> bool:
    if _is_range(first) or _is_range(second):
        return first == second
    return _padded(first, second)[0] == _padded(first, second)[1]


def _padded(first: Pattern, second: Pattern) -> tuple[str, str]:
    width = max(first[0], second[0])
    return "0" * (width - first[0]) + first[1], "0" * (width - second[0]) + second[1]


def _overlap(first: Resolved, second: Resolved, wildcards: str) -> bool:
    if _is_range(first) and _is_range(second):
        return first[0] <= second[1] and second[0] <= first[1]
    if _is_range(first) or _is_range(second):
        pattern, bounds = (second, first) if _is_range(first) else (first, second)
        return _pattern_meets_range(pattern, bounds, wildcards)
    return patterns_overlap(first, second, wildcards)


def _pattern_meets_range(pattern: Pattern, bounds: tuple[int, int], wildcards: str) -> bool:
    """True when some value that `pattern` matches lies in `bounds`. A bit that is not 0, 1 or a wildcard of the style (an x in a
    plain case) matches no integer value."""
    bits = pattern[1]
    free = [index for index, bit in enumerate(bits) if bit in wildcards]
    if any(bit not in "01" and bit not in wildcards for bit in bits) or len(free) > _ENUMERATE_LIMIT:
        return False
    base = [0 if bit in wildcards else int(bit) for bit in bits]
    for mask in range(1 << len(free)):
        digits = list(base)
        for place, index in enumerate(free):
            digits[index] = (mask >> place) & 1
        value = int("".join(map(str, digits)), 2)
        if bounds[0] <= value <= bounds[1]:
            return True
    return False
