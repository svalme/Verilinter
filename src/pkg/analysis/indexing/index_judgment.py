"""The judgment of an index site in one instance: is an index narrower than the array dimension it selects from needs.

The index has the width of a plain operand (`evaluate_simple_width`: a name, a select, a concatenation, a cast, a call, a sized
literal, a shift of one of those); an unsized literal and a computed result have none, so they are not judged. A dimension of
one element needs no index bits. Nothing here reads a syntax tree or a scope.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ..assignments.width_capacity import evaluate_simple_width
from ..assignments.width_judgment import LeafFacts
from .index_sites import IndexWidthSite


@dataclass(frozen=True)
class IndexJudgment:
    """The bits the array dimension needs and the bits the index has, for the first select whose index is too narrow."""

    needed: int
    have: int


def judge_index(
    site: IndexWidthSite, facts: LeafFacts, sizes_of: Callable[[tuple[str, int, int]], tuple[int, ...] | None]
) -> IndexJudgment | None:
    """The first select of `site` whose index has fewer bits than its dimension needs in the instance `facts` and `sizes_of`
    describe, or None when none has."""

    def width_of(leaf):
        fact = facts(leaf)
        # a named constant whose type came from its own value has no width of its own
        return None if fact is None else (None if fact.from_value else fact.width, fact.signed)

    for select in site.selects:
        sizes = sizes_of(select.array)
        if sizes is None or select.dimension >= len(sizes) or sizes[select.dimension] <= 1:
            continue
        needed = max(1, (sizes[select.dimension] - 1).bit_length())
        width = evaluate_simple_width(select.index, width_of)
        if width is not None and width < needed:
            return IndexJudgment(needed, width)
    return None
