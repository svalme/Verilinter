# src/pkg/semantic/symbol.py
from __future__ import annotations

from typing import TYPE_CHECKING, NotRequired, TypedDict

from ..vocabulary.symbols.symbol_kind import SymbolKind
from .driver_id import DriverId
from .write_region import WriteRegion

if TYPE_CHECKING:
    from ..vocabulary.findings.location import Location
    from ..vocabulary.symbols.storage_kind import StorageKind
    from ..vocabulary.symbols.port_direction import PortDirection
    from .scope import Scope


class UseEvent(TypedDict):
    location: Location | None
    read: bool
    write: bool
    driver_id: NotRequired[DriverId]
    driver_location: NotRequired[Location | None]
    branch_signature: NotRequired[tuple[tuple[str, int], ...]]
    statement_id: NotRequired[str]
    in_port_connection: NotRequired[bool]
    is_nonblocking_write: NotRequired[bool]
    loop_ids: NotRequired[tuple[str, ...]]
    write_region: NotRequired[WriteRegion]

class Symbol:
    """Represents a declared symbol (variable, signal, etc.) in the design."""

    def __init__(self, name: str, kind: SymbolKind | str) -> None:
        self.name = name
        self.kind = SymbolKind(kind)
        self.scope: Scope | None = None

        self.declarations: list[Location] = []
        self.uses: list[Location] = []
        self.use_events: list[UseEvent] = []

        self.is_port: bool = False
        self.is_function_return: bool = False
        self.port_direction: PortDirection | None = None  # when is_port
        self.msb: int | None = None
        self.lsb: int | None = None
        self.value: int | None = None
        self.is_constant: bool = False
        self.is_localparam: bool = False
        self.initializer_text: str | None = None
        self.packed_dimensions: list[tuple[str, str]] = []
        self.unpacked_dimensions: list[tuple[str, str]] = []
        self.is_read: bool = False
        self.is_written: bool = False
        self.use_count: int = 0
        self.read_count: int = 0
        self.write_count: int = 0
        self.is_used_in_port_connection: bool = False
        # Wired into a port connection whose port direction is not known, so an instance may drive it.
        self.in_unclassified_port_connection: bool = False
        # Connected to an output or inout port of an instance.
        self.is_driven_by_instance: bool = False
        self.has_declaration_initializer: bool = False
        self.is_event: bool = False
        # "net" or "variable" when the declaration says which (`wire w;` and `input wire p` are nets, `logic v;` and
        # `output logic p` are variables, an `inout` is a net); None when it does not say.
        self.storage_kind: StorageKind | None = None
        self.is_type_parameter: bool = False  # a `parameter type t` name; its width is unknown until overridden
        self.interface_type_name: str | None = None  # declared type name; an interface only once resolved
        self.named_type_dimension_count: int | None = None  # set when declared with a type name; the dimensions written after it

    def set_scope(self, scope: Scope | None) -> None:
        self.scope = scope

    def add_declaration(self, loc: Location) -> None:
        self.declarations.append(loc)

    def add_use(
        self,
        loc: Location | None,
        read: bool = False,
        write: bool = False,
        driver_id: DriverId | None = None,
        driver_location: Location | None = None,
        branch_signature: tuple[tuple[str, int], ...] | None = None,
        statement_id: str | None = None,
        in_port_connection: bool = False,
        is_nonblocking_write: bool = False,
        loop_ids: tuple[str, ...] = (),
        write_region: WriteRegion = (),
    ) -> None:
        if loc is not None:
            self.uses.append(loc)
        event: UseEvent = {"location": loc, "read": read, "write": write}
        if driver_id is not None:
            event["driver_id"] = driver_id
        if driver_location is not None:
            event["driver_location"] = driver_location
        if branch_signature is not None:
            event["branch_signature"] = branch_signature
        if statement_id is not None:
            event["statement_id"] = statement_id
        if in_port_connection:
            event["in_port_connection"] = True
        if is_nonblocking_write:
            event["is_nonblocking_write"] = True
        if loop_ids:
            event["loop_ids"] = loop_ids
        if write_region:
            event["write_region"] = write_region
        self.use_events.append(event)
        self.is_read |= read
        self.is_written |= write
        self.use_count += 1
        self.read_count += 1 if read else 0
        self.write_count += 1 if write else 0
        self.is_used_in_port_connection |= in_port_connection
        self.in_unclassified_port_connection |= in_port_connection

    def discount_port_connection_reads(self, count: int) -> None:
        """Take `count` of the reads recorded for port connections back, once the connections are known to be to output ports.
        The walk records the expression of every port connection as a read, because it does not yet know the port's direction;
        an output port only writes the signal. The events stay (they are still uses of the signal); they stop counting as reads."""
        for event in self.use_events:
            if count <= 0:
                break
            if event.get("in_port_connection") and event["read"] and not event["write"]:
                event["read"] = False
                self.read_count -= 1
                count -= 1
        self.is_read = self.read_count > 0

    @property
    def is_compile_time_constant(self) -> bool:
        """True for a parameter, localparam or enum member: a value fixed at elaboration, so its declared
        width and range do not bound how it is used."""
        return self.kind.is_compile_time_constant or self.is_constant or self.is_localparam

    @property
    def is_declared(self) -> bool:
        return bool(self.declarations)

    def is_explicit_kind(self, kind: SymbolKind) -> bool:
        """True when this is a genuine, explicitly-declared symbol of `kind`.

        Filters out declaration-less placeholder symbols --
        the entry guard most symbol rules need before applying their own
        condition (e.g. `sym.is_explicit_kind(SymbolKind.VARIABLE)` for
        `NO_UNDRIVEN_OUTPUT_PORT`/`READ_BEFORE_WRITE`/etc.,
        `sym.is_explicit_kind(SymbolKind.PARAMETER)` for `NO_UNUSED_PARAMETER`).
        """
        return self.kind == kind and self.is_declared

    @property
    def is_array(self) -> bool:
        """True if the symbol is declared with unpacked dimensions."""
        return bool(self.unpacked_dimensions)

