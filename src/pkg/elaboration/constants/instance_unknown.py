"""Why a constant has no value in one combination of a module: the cause behind a missing answer.

Stage 3e stores one entry for each expression in each generate scope of each combination. A judgment that gets no constant
from it skips the site, and the skip looks the same whatever the cause. `unknown_reason_of` names the cause from what is
stored, on demand, so that no judgment changes. An entry with no constant says why: the recorder stores the reason.
"""
from __future__ import annotations

from ..module_combos import Combination, ExpressionKey, ModuleCombinations
from ...vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason


def unknown_reason_of(
    found: ModuleCombinations, combination: Combination, scope: str, key: ExpressionKey
) -> ConstantUnknownReason | None:
    """The reason the expression at `key` has no constant in `scope` of `combination`, or None when it has one.

    - the scope holds no entry at all: no instance elaborates that generate block (`DEAD_BRANCH`), unless the walk stopped
      at its cap on this module, when the entry may be one of the bodies not walked (`LIMIT_REACHED`);
    - the scope holds entries but not this expression: it is not an integral expression the walk recorded (`UNFOLDABLE`);
    - the entry is empty: two places gave the expression different widths or signs (`CONFLICTING`);
    - the entry has no constant: the reason the recorder stored with it (`NOT_CONSTANT`, `UNFOLDABLE` or `CONFLICTING`).
    """
    entries = combination.scopes.get(scope)
    if not entries:
        return ConstantUnknownReason.LIMIT_REACHED if found.limited else ConstantUnknownReason.DEAD_BRANCH
    if key not in entries:
        return ConstantUnknownReason.LIMIT_REACHED if found.limited else ConstantUnknownReason.UNFOLDABLE
    entry = entries[key]
    if entry is None:
        return ConstantUnknownReason.CONFLICTING
    if entry.constant is None:
        return entry.missing or ConstantUnknownReason.NOT_CONSTANT
    return None
