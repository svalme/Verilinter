"""A symbol that crosses a process boundary comes back with the enum members it was sent with.

Symbols travel from the worker processes to the merge as text. A field that holds an enum member must be parsed back, or
a comparison with `is` against a member is false for every restored symbol and a rule that reads it stops reporting."""
from __future__ import annotations

import json

import pytest

from src.pkg.vocabulary.symbols.port_direction import PortDirection
from src.pkg.semantic.symbol import Symbol
from src.pkg.semantic.symbol_serialization import symbol_from_dict, symbol_to_dict
from src.pkg.vocabulary.symbols.storage_kind import StorageKind


@pytest.mark.parametrize("direction", list(PortDirection) + [None], ids=lambda d: str(d))
def test_a_port_direction_is_a_member_after_the_text_round_trip(direction: PortDirection | None) -> None:
    symbol = Symbol(name="p", kind="variable")
    symbol.is_port = direction is not None
    symbol.port_direction = direction

    restored = symbol_from_dict(json.loads(json.dumps(symbol_to_dict(symbol))))

    assert restored.port_direction is direction


@pytest.mark.parametrize("storage", list(StorageKind) + [None], ids=lambda s: str(s))
def test_a_storage_kind_is_a_member_after_the_text_round_trip(storage: StorageKind | None) -> None:
    symbol = Symbol(name="s", kind="variable")
    symbol.storage_kind = storage

    restored = symbol_from_dict(json.loads(json.dumps(symbol_to_dict(symbol))))

    assert restored.storage_kind is storage
