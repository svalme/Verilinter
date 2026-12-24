"""The conditions a width-check site sits under, recorded from syntax for a later judgment.

A guard is the `if`, `?:`, `&&` or `||` whose arm holds the site. The value of its condition is a fact of each elaborated
instance, so the site only records the condition as a leaf and the arm it is in. The select sites and the assignment sites
read the guards the same way, through the walk's own memo (`Context.collect_above`), so no extra walk is made for them.
"""
from __future__ import annotations
from ...caching.tags import query_key

from collections.abc import Callable
from dataclasses import dataclass

from ...parser.syntax import guarded_arm, plain_condition, short_circuit_guard
from .width_shapes.builder import condition_leaf
from .width_shapes.model import Leaf, shape_from_payload, shape_to_payload


_SITE_GUARDS_QUERY = query_key("site_guards", __name__)


@dataclass(frozen=True)
class SiteGuard:
    """A condition the site sits under. `when` is the value the condition has when this arm is taken. When the condition is a
    constant in an instance that does not give it that value, the site is never reached there."""

    condition: Leaf
    when: bool


def guards_to_payload(guards: tuple[SiteGuard, ...]) -> list[dict]:
    return [{"condition": shape_to_payload(item.condition), "when": item.when} for item in guards]


def guards_from_payload(payload: list[dict]) -> tuple[SiteGuard, ...]:
    conditions = [shape_from_payload(item["condition"]) for item in payload]
    if not all(isinstance(condition, Leaf) for condition in conditions):
        raise ValueError("a guard condition is not a leaf")
    return tuple(SiteGuard(condition, bool(item["when"])) for condition, item in zip(conditions, payload))


def guard_blocks(guards: tuple[SiteGuard, ...], constant_of: Callable[[Leaf], int | None]) -> bool:
    """True when a guard has a constant condition in the instance behind `constant_of` that does not give it the value the arm
    of the site needs: the instance never takes the arm, so the site is not reached there. A condition that is not a constant
    there blocks nothing."""
    for guard in guards:
        condition = constant_of(guard.condition)
        if condition is not None and (condition != 0) != guard.when:
            return True
    return False


def guards_above(ctx: object, manager: object) -> tuple[SiteGuard, ...]:
    """The conditions above the node of `ctx` (`c ? x : y`, `if (c) ...`, `c && x`) with the arm it is in, innermost first. A
    condition that is not one plain expression, or has no key, is left out: the site is then judged as if it were not guarded."""

    def guard_of(ancestor: object, child: object) -> SiteGuard | None:
        arm = guarded_arm(ancestor.raw, child.raw)
        condition = plain_condition(ancestor.raw) if arm is not None else None
        if condition is None:
            operand = short_circuit_guard(ancestor.raw, child.raw)  # the right operand of `&&` or `||`
            condition, arm = operand if operand is not None else (None, None)
        if condition is None:
            return None
        leaf = condition_leaf(condition, manager)
        return None if leaf is None else SiteGuard(leaf, arm)

    return ctx.collect_above(_SITE_GUARDS_QUERY, guard_of)
