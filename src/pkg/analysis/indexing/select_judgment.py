"""The judgment of a select site in one instance: is a constant index, bound or width outside the packed dimension it indexes.

A select under a condition that is a constant in the instance and keeps its arm from being taken is not judged there, unless
the vector's declared ranges and the constant parts of the selectors are literals: no configuration makes such an index valid. The dimension is the one the vector has in the instance (`LeafFact.ranges`); a vector with no packed dimension (an integer, a
struct) is taken as `[width-1:0]`. A selector whose constant parts are not constants in the instance is not judged, and a
selector past the vector's packed dimensions is not judged. Nothing here reads a syntax tree or a scope.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...parser.syntax import SelectShape
from ..assignments.width_judgment import LeafFacts
from ..expressions.width_shape_constants import shape_constant
from .select_sites import SelectWidthSite


@dataclass(frozen=True)
class SelectJudgment:
    """The first select part found outside its dimension: the value, and the lowest and highest index the dimension has."""

    value: int
    low: int
    high: int
    shape: SelectShape


def judge_select(site: SelectWidthSite, facts: LeafFacts) -> SelectJudgment | None:
    """The first constant of `site` that falls outside its dimension in the instance `facts` describes, or None when none does
    or the instance gives the vector no fact."""
    fact = facts(site.base)
    if fact is None:
        return None

    def constant_of(leaf):
        found = facts(leaf)
        return None if found is None else found.constant

    for guard in site.guards:
        condition = constant_of(guard.condition)
        if condition is not None and (condition != 0) != guard.when and not site.fixed_bounds:
            return None  # the instance never takes the arm, and another configuration that takes it could make the index valid

    for selector in site.selectors:
        if fact.ranges:
            if selector.dimension >= len(fact.ranges):
                continue
            left, right = fact.ranges[selector.dimension]
            low, high = min(left, right), max(left, right)
        else:
            low, high = 0, fact.width - 1
        values = [shape_constant(operand, constant_of) for operand in selector.operands]
        if selector.shape in (SelectShape.ASCENDING, SelectShape.DESCENDING):
            width = values[0]
            if width is not None and width > high - low + 1:
                return SelectJudgment(width, low, high, selector.shape)
            continue
        for value in values:
            if value is not None and (value < low or value > high):
                return SelectJudgment(value, low, high, selector.shape)
    return None
