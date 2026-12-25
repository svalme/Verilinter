"""A driver id is a record of what names the driver: equal ids are one driver, and a stored id comes back as the same record."""
from __future__ import annotations

import json

import pytest

from src.pkg.semantic.driver_id import BlockDriverId, ClockingDriverId, DriverId, InstanceDriverId
from src.pkg.semantic.symbol import Symbol
from src.pkg.semantic.symbol_serialization import (
    driver_id_from_payload,
    driver_id_to_payload,
    symbol_from_dict,
    symbol_to_dict,
)

BLOCK = BlockDriverId("SyntaxKind.AlwaysBlock", "f.sv", 3, 1)
INSTANCE = InstanceDriverId("f.sv", 12, 1, "u0", "q")
CLOCKING = ClockingDriverId("f.sv", 20, 3)


@pytest.mark.parametrize("driver_id", [BLOCK, INSTANCE, CLOCKING])
def test_a_driver_id_survives_a_json_round_trip_as_the_same_record(driver_id: DriverId) -> None:
    stored = json.loads(json.dumps(driver_id_to_payload(driver_id)))

    assert driver_id_from_payload(stored) == driver_id


def test_the_kinds_of_id_are_never_equal_even_with_the_same_place() -> None:
    assert len({BlockDriverId("x", "f.sv", 1, 1), ClockingDriverId("f.sv", 1, 1), InstanceDriverId("f.sv", 1, 1, "x", "p")}) == 3


def test_a_name_with_a_colon_does_not_merge_two_instances_or_ports() -> None:
    # an escaped identifier may hold a colon; the two ids differ in a field, so nothing is split on a delimiter
    first = InstanceDriverId("f.sv", 1, 1, "a:b", "c")
    second = InstanceDriverId("f.sv", 1, 1, "a", "b:c")

    assert first != second
    assert driver_id_from_payload(driver_id_to_payload(first)) == first
    assert driver_id_from_payload(driver_id_to_payload(second)) == second


def test_a_payload_of_an_unknown_kind_is_refused() -> None:
    with pytest.raises(ValueError):
        driver_id_from_payload({"type": "other", "file": "f.sv"})


def test_a_symbol_keeps_the_driver_ids_of_its_events_through_its_stored_form() -> None:
    symbol = Symbol(name="s", kind="variable")
    symbol.add_use({"line": 1, "col": 1}, write=True, driver_id=BLOCK)
    symbol.add_use({"line": 2, "col": 1}, write=True, driver_id=INSTANCE)
    symbol.add_use({"line": 3, "col": 1}, write=True, driver_id=CLOCKING)
    symbol.add_use({"line": 4, "col": 1}, read=True)

    loaded = symbol_from_dict(json.loads(json.dumps(symbol_to_dict(symbol))))

    assert [event.get("driver_id") for event in loaded.use_events] == [BLOCK, INSTANCE, CLOCKING, None]
