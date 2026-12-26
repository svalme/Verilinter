"""The judgment of a case items site in one instance: are two items the same, do two items match a common value, and do the
items leave a value of the selector unmatched.

Each item is resolved to a bit pattern or a range of values: a literal keeps its pattern, a named or computed item takes the
value the instance gives it when every name it reads is a constant there, and a range takes the values of its bounds. An item with no value in the instance is left out
of the comparison, so the others are still compared. Nothing here reads a syntax tree or a scope.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...vocabulary.expressions.case_bit import CaseBit
from ...vocabulary.expressions.case_style import CaseStyle
from ...vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from ..transfers.leaf_facts import LeafFacts
from ..transfers.width_capacity import evaluate_simple_width
from ..expressions.width_shapes.constants import shape_constant
from .case_bit_patterns import Pattern, pattern_of_value, patterns_overlap
from .case_items import CaseItem, CaseItemsSite, PatternItem, ValueItem

_WILDCARDS = {
    CaseStyle.CASE: frozenset[CaseBit](),
    CaseStyle.CASEZ: frozenset({CaseBit.Z, CaseBit.ANY}),
    CaseStyle.CASEX: frozenset({CaseBit.X, CaseBit.Z, CaseBit.ANY}),
    CaseStyle.INSIDE: frozenset({CaseBit.X, CaseBit.Z, CaseBit.ANY}),
}
_ENUMERATE_LIMIT = 12  # wildcard bits of a pattern checked against a range value by value


@dataclass(frozen=True)
class CaseItemsJudgment:
    """What two items of the case do in one instance. `duplicate` says two items are the same value; `overlapping` says two
    items match a common value (a duplicate is one, and so are a wildcard that covers a value and ranges that meet)."""

    duplicate: bool
    overlapping: bool
    not_full: bool | None = None  # the items provably leave a selector value unmatched; None when the coverage is not judged
    unknown_items: int = 0  # items that name a constant the compiler could not reduce to an integer (a wildcard digit): not compared


@dataclass(frozen=True)
class ValueRange:
    """The values of an item that is a range, both ends included."""

    low: int
    high: int


Resolved = Pattern | ValueRange


def judge_case_items(site: CaseItemsSite, facts: LeafFacts) -> CaseItemsJudgment | None:
    """The judgment of `site` where `facts` answers for its leaves, or None when fewer than two items have a value."""

    def constant_of(leaf):
        fact = facts(leaf)
        return None if fact is None else fact.constant

    every = [_resolve(item, constant_of) for item in site.items]
    resolved = [item for item in every if item is not None]
    wildcards = _WILDCARDS[site.style]
    not_full = _not_full(site, resolved, len(resolved) == len(every), wildcards, facts)
    unknown = sum(1 for item in site.items if _has_unfoldable_value(item, facts))
    if len(resolved) < 2 and not_full is None and not unknown:
        return None
    duplicate, overlapping = _duplicate_and_overlapping(resolved, wildcards)
    return CaseItemsJudgment(duplicate, overlapping, not_full, unknown)


def _duplicate_and_overlapping(resolved: list[Resolved], wildcards: frozenset[CaseBit]) -> tuple[bool, bool]:
    """Whether two items are the same value, and whether two items match a common value (the same value is one).

    Two items that name a single value (no wildcard bit, not a range) match a common value exactly when they are the same
    value, so those are found with one pass over a table of the values. Only an item with a wildcard bit or a range is
    compared with the others, one by one, so the work follows the number of items and not the number of pairs of items."""
    width = max((item.width for item in resolved if isinstance(item, Pattern)), default=0)
    seen: set[str | ValueRange] = set()
    duplicate = False
    for item in resolved:
        key = item.padded(width) if isinstance(item, Pattern) else item
        if key in seen:
            duplicate = True
            break
        seen.add(key)
    if duplicate:
        return True, True
    for index, item in enumerate(resolved):
        if _names_one_value(item, wildcards):
            continue
        for other_index, other in enumerate(resolved):
            if other_index != index and (other_index < index or _names_one_value(other, wildcards)) and _overlap(item, other, wildcards):
                return False, True
    return False, False


def _names_one_value(item: Resolved, wildcards: frozenset[CaseBit]) -> bool:
    """A pattern with no wildcard bit: it matches one value. A range matches several."""
    return isinstance(item, Pattern) and item.names_one_value(wildcards)


def _has_unfoldable_value(item: CaseItem, facts: LeafFacts) -> bool:
    """True when `item` names constants in this instance and at least one has no integer value because the compiler could not
    reduce it to one (a parameter with a wildcard digit is the case in point). An item that reads a runtime signal is a condition,
    not a label, and an item whose name has no entry in the instance is not judged here."""
    if not isinstance(item, ValueItem) or not item.names:
        return False
    found = [facts(name) for name in item.names]
    if any(fact is None for fact in found):
        return False
    if any(fact.constant is None and fact.missing is not ConstantUnknownReason.UNFOLDABLE for fact in found):
        return False
    return any(fact.constant is None for fact in found)


def _not_full(site: CaseItemsSite, resolved: list[Resolved], every_item: bool, wildcards: frozenset[CaseBit], facts: LeafFacts) -> bool | None:
    """True when the items cover fewer values than the selector can take. None when the coverage is not judged: no selector was
    kept, an item has no value in the instance, the selector has no plain width, or an item is wider than the selector (the
    code does not settle the coverage then)."""
    if site.selector is None or not every_item:
        return None

    def width_of(leaf):
        fact = facts(leaf)
        return None if fact is None else (None if fact.from_value else fact.width, fact.signed)

    width = evaluate_simple_width(site.selector, width_of)
    if width is None or width <= 0:
        return None
    covered = widest = 0
    for item in resolved:
        if isinstance(item, ValueRange):
            covered += item.high - item.low + 1
            widest = max(widest, item.high.bit_length())
        else:
            covered += 2 ** sum(1 for bit in item.bits if bit in wildcards)
            widest = max(widest, item.width)
    if widest > width:
        return None
    return covered < 2**width


def _resolve(item: CaseItem, constant_of) -> Resolved | None:
    if isinstance(item, PatternItem):
        return Pattern(item.width, item.bits)
    if isinstance(item, ValueItem):
        # an item that reads a runtime signal is a condition (`ENABLE && ready`), not a label with a value, even where the
        # compiler folds it (`0 && ready` is 0): only an item whose every name is a constant in the instance is compared
        if any(constant_of(name) is None for name in item.names):
            return None
        value = shape_constant(item.shape, constant_of)
        value = constant_of(item.text) if value is None else value
        return None if value is None else pattern_of_value(value)
    low, high = shape_constant(item.low, constant_of), shape_constant(item.high, constant_of)
    return None if low is None or high is None or low > high else ValueRange(low, high)


def _overlap(first: Resolved, second: Resolved, wildcards: frozenset[CaseBit]) -> bool:
    if isinstance(first, ValueRange) and isinstance(second, ValueRange):
        return first.low <= second.high and second.low <= first.high
    if isinstance(first, ValueRange):
        return _pattern_meets_range(second, first, wildcards)  # type: ignore[arg-type]
    if isinstance(second, ValueRange):
        return _pattern_meets_range(first, second, wildcards)
    return patterns_overlap(first, second, wildcards)


def _pattern_meets_range(pattern: Pattern, bounds: ValueRange, wildcards: frozenset[CaseBit]) -> bool:
    """True when some value that `pattern` matches lies in `bounds`. A bit that is not 0, 1 or a wildcard of the style (an x in a
    plain case) matches no integer value."""
    bits = pattern.bits
    free = [index for index, bit in enumerate(bits) if bit in wildcards]
    if any(bit not in "01" and bit not in wildcards for bit in bits) or len(free) > _ENUMERATE_LIMIT:
        return False
    base = [0 if bit in wildcards else int(bit) for bit in bits]
    for mask in range(1 << len(free)):
        digits = list(base)
        for place, index in enumerate(free):
            digits[index] = (mask >> place) & 1
        value = int("".join(map(str, digits)), 2)
        if bounds.low <= value <= bounds.high:
            return True
    return False
