"""The conditions a width-check site sits under, recorded from syntax for a later judgment.

A guard is the `if`, `?:`, `&&` or `||` whose arm holds the site. The value of its condition is a fact of each elaborated
instance, so the site only records the condition as a leaf and the arm it is in. The select sites and the assignment sites
read the guards the same way, through the walk's own memo (`Context.collect_above`), so no extra walk is made for them.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...parser.syntax import guarded_arm, plain_condition, short_circuit_guard
from .width_shape_builder import condition_leaf
from .width_shapes import Leaf


@dataclass(frozen=True)
class SiteGuard:
    """A condition the site sits under. `when` is the value the condition has when this arm is taken. When the condition is a
    constant in an instance that does not give it that value, the site is never reached there."""

    condition: Leaf
    when: bool


def leaf_to_payload(leaf: Leaf) -> list:
    return [leaf.path, list(leaf.span), leaf.call_site and list(leaf.call_site), leaf.is_name]


def leaf_from_payload(payload: list) -> Leaf:
    path, span, call_site, is_name = payload
    return Leaf(str(path), (int(span[0]), int(span[1])), bool(is_name), None if call_site is None else (str(call_site[0]), int(call_site[1])))


def guards_to_payload(guards: tuple[SiteGuard, ...]) -> list[dict]:
    return [{"condition": leaf_to_payload(item.condition), "when": item.when} for item in guards]


def guards_from_payload(payload: list[dict]) -> tuple[SiteGuard, ...]:
    return tuple(SiteGuard(leaf_from_payload(item["condition"]), bool(item["when"])) for item in payload)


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

    return ctx.collect_above("site_guards", guard_of)
