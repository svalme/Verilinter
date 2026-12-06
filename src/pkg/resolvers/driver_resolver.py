"""Answers who writes and who reads a symbol, from the use events its walk recorded."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..vocabulary.symbols.storage_kind import StorageKind
from ..vocabulary.findings.location import Location
from ..semantic.driver_kind import DriverKind
from .instance_effects import is_instance_driver_id
from ..semantic.symbol import Symbol, UseEvent

if TYPE_CHECKING:
    from ..semantic.symbol_table import SymbolTable


CLOCKING_DRIVER_PREFIX = "clocking:"


def clocking_driver_id(location: Location | None) -> str:
    """The driver id of a clocking block declared at `location`: its outputs write the signals it names."""
    loc = location or {}
    return f"{CLOCKING_DRIVER_PREFIX}{loc.get('file', '')}:{loc.get('line', 0)}:{loc.get('col', 0)}"


def is_clocking_driver_id(driver_id: object) -> bool:
    return isinstance(driver_id, str) and driver_id.startswith(CLOCKING_DRIVER_PREFIX)


@dataclass(frozen=True)
class Driver:
    """One driver of a symbol: the procedural block, continuous assign or instance port that owns a set of
    writes. `location` is where the driver sits (from its first write that records one)."""

    id: str
    location: Location | None
    events: tuple[UseEvent, ...]

    @property
    def is_instance(self) -> bool:
        return is_instance_driver_id(self.id)


def write_events(symbol: Symbol) -> list[UseEvent]:
    """Every write use of the symbol, in the order the walk recorded them."""
    return [event for event in symbol.use_events if event["write"]]


def is_declared_default_write(symbol: Symbol, event: UseEvent) -> bool:
    """The default value of an input port (`input logic a = 1'b0`) is recorded as a write at the declaration, with no
    driver. It supplies a value when the port is left unconnected and is not a write to the port."""
    return (
        symbol.has_declaration_initializer
        and event.get("driver_id") is None
        and event.get("location") in symbol.declarations
    )


def read_events(symbol: Symbol) -> list[UseEvent]:
    """Every use of the symbol that is not a pure write: a read, or a read and write together."""
    return [event for event in symbol.use_events if event["read"]]


class DriverResolver:
    """Groups a symbol's write events by the driver that owns them.

    A write belongs to a driver when its event carries a driver id. An instance output port is a driver
    like a procedural block, told apart by its id (`Driver.is_instance`), so a rule that judges only
    one kind asks for it. Drivers come in the order of their first write. It reads the symbol and never
    changes it.
    """

    def __init__(self, symbol_table: SymbolTable) -> None:
        self._table = symbol_table

    def writes(self, symbol: Symbol) -> list[UseEvent]:
        return write_events(symbol)

    def reads(self, symbol: Symbol) -> list[UseEvent]:
        return read_events(symbol)

    def instance_writes(self, symbol: Symbol) -> list[UseEvent]:
        return [event for event in write_events(symbol) if is_instance_driver_id(event.get("driver_id"))]

    def other_writes(self, symbol: Symbol) -> list[UseEvent]:
        return [event for event in write_events(symbol) if not is_instance_driver_id(event.get("driver_id"))]

    def kind_of(self, driver_id: str | None) -> DriverKind | None:
        """What owns the writes of a driver id, or None for a driver that is not a continuous assign or a
        procedural block (an instance port, a clocking block) and for an id the walk did not record."""
        return self._table.driver_kind(driver_id)

    def is_checked_always(self, driver_id: str | None) -> bool:
        """True when the driver is an `always_comb`, `always_ff` or `always_latch` block, whose keyword states that
        no other process writes its targets."""
        return self._table.is_checked_always_driver(driver_id)

    def resolves_drivers(self, symbol: Symbol, first_id: str | None, other_id: str | None) -> bool:
        """True when the language accepts both drivers on the signal: both drive continuously (a continuous assign
        or an instance port) and the signal is not known to be a variable. A net resolves its continuous drivers;
        a variable accepts one continuous driver and no other writer. A procedural write beside another driver is
        not resolved here. A claim that the language rules a pair out needs the declaration to say variable, so a
        signal whose declaration does not say which is judged as the weaker claim."""
        if symbol.storage_kind is StorageKind.VARIABLE:
            return False
        return all(self._drives_continuously(driver_id) for driver_id in (first_id, other_id))

    def _drives_continuously(self, driver_id: str | None) -> bool:
        if is_instance_driver_id(driver_id):
            return True
        kind = self._table.driver_kind(driver_id)
        return kind is not None and kind.is_continuous

    def combinational_events(self, symbol: Symbol) -> list[tuple[str, UseEvent]]:
        """`(driver id, event)` for each read or write of the symbol made by combinational logic: a continuous
        assign or a level-sensitive block."""
        found: list[tuple[str, UseEvent]] = []
        for event in symbol.use_events:
            driver_id = event.get("driver_id")
            kind = self._table.driver_kind(driver_id)
            if driver_id is not None and kind is not None and kind.is_combinational_logic:
                found.append((driver_id, event))
        return found

    def drivers(self, symbol: Symbol, *, instance: bool | None = None, located: bool = False) -> list[Driver]:
        """The drivers of the symbol. `instance` keeps only instance drivers (True) or only the others
        (False); `located` leaves out a write that records no driver location."""
        events_by_id: dict[str, list[UseEvent]] = {}
        locations: dict[str, Location | None] = {}
        for event in write_events(symbol):
            driver_id = event.get("driver_id")
            if driver_id is None:
                continue
            driver_location = event.get("driver_location")
            if located and driver_location is None:
                continue
            if instance is not None and is_instance_driver_id(driver_id) is not instance:
                continue
            events_by_id.setdefault(driver_id, []).append(event)
            if locations.get(driver_id) is None:
                locations[driver_id] = driver_location
        return [Driver(driver_id, locations[driver_id], tuple(events)) for driver_id, events in events_by_id.items()]
