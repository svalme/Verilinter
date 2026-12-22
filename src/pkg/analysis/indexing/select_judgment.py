"""The judgment of a select site in one instance: is a constant index, bound or width outside the packed dimension it indexes.

An element select of an unpacked array is judged against the size the array has in the instance: an index below the lowest the
declaration gives, or past the highest, is outside. An array whose size the instance does not give (two declarations at one
place gave different sizes) is not judged.

A select under a condition that is a constant in the instance and keeps its arm from being taken is not judged there, unless
the vector's declared ranges and the constant parts of the selectors are literals: no configuration makes such an index valid. The dimension is the one the vector has in the instance (`LeafFact.ranges`); a vector with no packed dimension (an integer, a
struct) is taken as `[width-1:0]`. A selector whose constant parts are not constants in the instance is not judged, and a
selector past the vector's packed dimensions is not judged. Nothing here reads a syntax tree or a scope.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ...parser.syntax import SelectShape
from ..transfers.leaf_facts import LeafFacts, constant_of
from ..expressions.site_guards import guard_blocks
from ..expressions.width_shapes.constants import shape_constant
from .select_sites import SelectWidthSite


@dataclass(frozen=True)
class SelectJudgment:
    """The first select part found outside its dimension: the value, and the lowest and highest index the dimension has. `shape` is
    the form of the select; an element of an unpacked array is a bit select."""

    value: int
    low: int
    high: int
    shape: SelectShape


def judge_select(
    site: SelectWidthSite,
    facts: LeafFacts,
    sizes_of: Callable[[tuple[str, int, int]], tuple[int, ...] | None] = lambda _array: None,
) -> SelectJudgment | None:
    """The first constant of `site` that falls outside its dimension in the instance `facts` and `sizes_of` describe, or None
    when none does or the instance gives the vector no fact."""
    constants = constant_of(facts)
    if not site.fixed_bounds and guard_blocks(site.guards, constants):
        return None  # the instance never takes the arm, and another configuration that takes it could make the index valid

    found = _element_outside(site, constants, sizes_of)
    if found is not None:
        return found
    fact = facts(site.base)
    if fact is None:
        return None

    for selector in site.selectors:
        if fact.ranges:
            if selector.dimension >= len(fact.ranges):
                continue
            left, right = fact.ranges[selector.dimension]
            low, high = min(left, right), max(left, right)
        else:
            low, high = 0, fact.width - 1
        values = [shape_constant(operand, constants) for operand in selector.operands]
        if selector.shape in (SelectShape.ASCENDING, SelectShape.DESCENDING):
            width = values[0]
            if width is not None and width > high - low + 1:
                return SelectJudgment(width, low, high, selector.shape)
            continue
        for value in values:
            if value is not None and (value < low or value > high):
                return SelectJudgment(value, low, high, selector.shape)
    return None


def _element_outside(site: SelectWidthSite, constants, sizes_of) -> SelectJudgment | None:
    """The first element select of `site` whose constant index is outside the unpacked dimension it picks from."""
    for element in site.elements:
        sizes = sizes_of(element.array)
        if sizes is None or element.dimension >= len(sizes):
            continue
        value = shape_constant(element.index, constants)
        low, high = element.low, element.low + sizes[element.dimension] - 1
        if value is not None and (value < low or value > high):
            return SelectJudgment(value, low, high, SelectShape.BIT)
    return None
