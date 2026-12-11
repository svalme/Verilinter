"""Why a constant has no value in one combination of a module: the cause behind a missing answer.

Stage 3e stores one entry for each expression in each generate scope of each combination. A judgment that gets no constant
from it skips the site, and the skip looks the same whatever the cause. `unknown_reason_of` names the cause from what is
stored, on demand, so that no judgment changes. It is an approximation until the entry records why its constant is missing:
a constant the compiler could not fold (a real or a string) and an expression that is not constant at all both read as
`NOT_CONSTANT`.
"""
from __future__ import annotations

from ..module_combos import Combination, ExpressionKey, ModuleCombinations
from .unknown_reason import ConstantUnknownReason


def unknown_reason_of(
    found: ModuleCombinations, combination: Combination, scope: str, key: ExpressionKey
) -> ConstantUnknownReason | None:
    """The reason the expression at `key` has no constant in `scope` of `combination`, or None when it has one.

    - the scope holds no entry at all: no instance elaborates that generate block (`DEAD_BRANCH`), unless the walk stopped
      at its cap on this module, when the entry may be one of the bodies not walked (`LIMIT_REACHED`);
    - the scope holds entries but not this expression: it is not an integral expression the walk recorded (`UNFOLDABLE`);
    - the entry is empty: two places gave the expression different widths or signs (`CONFLICTING`);
    - the entry has no constant: the compiler gave the expression no integer value (`NOT_CONSTANT`).
    """
    entries = combination.scopes.get(scope)
    if not entries:
        return ConstantUnknownReason.LIMIT_REACHED if found.limited else ConstantUnknownReason.DEAD_BRANCH
    if key not in entries:
        return ConstantUnknownReason.LIMIT_REACHED if found.limited else ConstantUnknownReason.UNFOLDABLE
    entry = entries[key]
    if entry is None:
        return ConstantUnknownReason.CONFLICTING
    if entry[2] is None:
        return ConstantUnknownReason.NOT_CONSTANT
    return None
