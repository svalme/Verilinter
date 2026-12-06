"""The reset a procedural block states, as the symbol table records it for `NO_MIXED_RESET_STYLE`."""
from __future__ import annotations

import dataclasses

import pytest

from src.pkg.semantic.models.reset_style import ResetStyle
from src.pkg.semantic.models import ResetStyleEvent
from src.pkg.semantic.symbol_table import SymbolTable


def _event(**changes: object) -> ResetStyleEvent:
    fields = dict(
        module_name="m", style=ResetStyle.ASYNC, is_stated=True, evidence=frozenset({"rst_n"}),
        location={"line": 3, "col": 1, "file": "a.sv"}, branches=(("g", 0),),
    )
    fields.update(changes)
    return ResetStyleEvent(**fields)  # type: ignore[arg-type]


def test_the_symbol_table_keeps_the_events_in_the_order_they_were_registered() -> None:
    table = SymbolTable()
    first, second = _event(), _event(style=ResetStyle.SYNC, is_stated=False, evidence=frozenset(), branches=())

    table.register_reset_style_event(first)
    table.register_reset_style_event(second)

    assert table.reset_style_events == [first, second]


def test_an_event_of_a_block_with_no_reset_has_no_style_and_is_not_stated() -> None:
    silent = _event(style=None, is_stated=False, evidence=frozenset(), branches=())

    assert silent.style is None and not silent.is_stated and silent.evidence == frozenset()


def test_an_event_cannot_be_changed_after_it_is_recorded() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        _event().style = ResetStyle.SYNC  # type: ignore[misc]
