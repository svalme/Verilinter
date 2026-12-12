"""The cause behind a missing constant in one combination, from what Stage 3e stored."""
from __future__ import annotations

import pytest

from src.pkg.elaboration.constants.instance_unknown import unknown_reason_of
from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason as Reason
from src.pkg.elaboration.module_combos import Combination, ExpressionEntry, ModuleCombinations
from src.pkg.source_keys.keys import SourceKey

KEY = (SourceKey("m.sv", 10, 12, None), True)
OTHER = (SourceKey("m.sv", 20, 22, None), True)


def _found(entries: dict | None, *, limited: bool = False, scope: str = "") -> tuple[ModuleCombinations, Combination]:
    combination = Combination(params=())
    if entries is not None:
        combination.scopes[scope] = entries
    return ModuleCombinations(combinations=[combination], limited=limited), combination


def test_an_entry_with_a_constant_has_no_reason() -> None:
    found, combination = _found({KEY: ExpressionEntry(8, False, 9, False)})

    assert unknown_reason_of(found, combination, "", KEY) is None


def test_an_entry_with_no_constant_is_not_constant() -> None:
    found, combination = _found({KEY: ExpressionEntry(8, False, None, False)})

    assert unknown_reason_of(found, combination, "", KEY) is Reason.NOT_CONSTANT


def test_an_entry_says_the_reason_it_stored() -> None:
    found, combination = _found({KEY: ExpressionEntry(8, False, None, False, Reason.UNFOLDABLE)})

    assert unknown_reason_of(found, combination, "", KEY) is Reason.UNFOLDABLE


def test_an_entry_two_places_disagreed_on_is_conflicting() -> None:
    found, combination = _found({KEY: None})

    assert unknown_reason_of(found, combination, "", KEY) is Reason.CONFLICTING


def test_a_scope_with_no_entry_is_a_dead_branch() -> None:
    found, combination = _found(None)

    assert unknown_reason_of(found, combination, "g", KEY) is Reason.DEAD_BRANCH


def test_an_expression_missing_from_a_scope_that_has_others_is_not_an_integer_the_walk_recorded() -> None:
    found, combination = _found({OTHER: ExpressionEntry(8, False, 1, False)})

    assert unknown_reason_of(found, combination, "", KEY) is Reason.UNFOLDABLE


@pytest.mark.parametrize("entries", [None, {OTHER: ExpressionEntry(8, False, 1, False)}])
def test_a_missing_answer_in_a_capped_module_may_be_a_body_not_walked(entries: dict | None) -> None:
    found, combination = _found(entries, limited=True)

    assert unknown_reason_of(found, combination, "", KEY) is Reason.LIMIT_REACHED


def test_a_known_constant_in_a_capped_module_is_still_known() -> None:
    found, combination = _found({KEY: ExpressionEntry(8, False, 9, False)}, limited=True)

    assert unknown_reason_of(found, combination, "", KEY) is None
