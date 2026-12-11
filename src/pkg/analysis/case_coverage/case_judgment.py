"""The `full_case` half of a case site in one instance: do the constant items cover fewer values than the selector can take.

The selector has the width of a plain operand (`evaluate_simple_width`); a computed selector has none and is not judged.
Nothing here reads a syntax tree or a scope.
"""
from __future__ import annotations

from ..assignments.width_capacity import evaluate_simple_width
from ..assignments.width_judgment import LeafFacts
from .case_sites import CaseWidthSite


def case_is_not_full(site: CaseWidthSite, facts: LeafFacts) -> bool | None:
    """True when the items provably leave a selector value unmatched in the instance behind `facts`; None when the site has
    no items to judge or the instance gives the selector no plain width."""
    if site.coverage is None or site.selector is None:
        return None

    def width_of(leaf):
        fact = facts(leaf)
        return None if fact is None else (None if fact.from_value else fact.width, fact.signed)

    width = evaluate_simple_width(site.selector, width_of)
    if width is None or width <= 0:
        return None
    if site.coverage.widest > width:
        return False  # an item wider than the selector: the code does not settle the coverage
    return site.coverage.covered < 2**width
