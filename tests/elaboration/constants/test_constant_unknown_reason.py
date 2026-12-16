"""The reasons a constant has no value."""
from __future__ import annotations

import pytest

from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason


def test_the_reasons_are_the_causes_named_in_the_design() -> None:
    assert {reason.name for reason in ConstantUnknownReason} == {
        "NO_INSTANCE",
        "NO_ELABORATED_INSTANCE",
        "NOT_CONSTANT",
        "UNFOLDABLE",
        "DEAD_BRANCH",
        "LIMIT_REACHED",
        "UNRESOLVED",
        "CONFLICTING",
    }


def test_a_reason_equals_and_parses_from_its_string() -> None:
    assert ConstantUnknownReason("no_instance") is ConstantUnknownReason.NO_INSTANCE
    assert ConstantUnknownReason.NO_INSTANCE == "no_instance"


def test_an_unknown_string_is_rejected() -> None:
    with pytest.raises(ValueError):
        ConstantUnknownReason("whatever")


def test_an_instantiated_module_with_no_elaborated_instance_is_not_a_module_with_no_instance() -> None:
    """A module nobody instantiates is a top and is elaborated; one instantiated only in a branch the design does not select is not."""
    assert ConstantUnknownReason.NO_ELABORATED_INSTANCE is not ConstantUnknownReason.NO_INSTANCE
    assert ConstantUnknownReason("no_elaborated_instance") is ConstantUnknownReason.NO_ELABORATED_INSTANCE
