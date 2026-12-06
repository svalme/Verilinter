# src/pkg/semantic/symbol.py
from __future__ import annotations

from typing import TYPE_CHECKING, NotRequired, TypedDict

from .driver_evidence import DriverEvidence
from .driver_kind import DriverKind
from ..vocabulary.symbols.symbol_kind import SymbolKind
from .write_region import WriteRegion

if TYPE_CHECKING:
    from ..vocabulary.findings.location import Location
    from ..vocabulary.symbols.storage_kind import StorageKind
    from ..vocabulary.symbols.port_direction import PortDirection
    from .scope import Scope
    from .symbol_table import SymbolTable


class UseEvent(TypedDict):
    location: Location | None
    read: bool
    write: bool
    driver_id: NotRequired[str]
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
        self.bit_width: int | None = None
        self.msb: int | None = None
        self.lsb: int | None = None
        self.is_signed: bool | None = None
        self.value: int | None = None
        self.is_constant: bool = False
        self.is_localparam: bool = False
        self.initializer_text: str | None = None
        self.packed_dimensions: list[tuple[str, str]] = []
        self.packed_dimension_widths: list[int | None] = []
        self.unpacked_dimensions: list[tuple[str, str]] = []
        self.unpacked_dimension_widths: list[int | None] = []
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
        self.member_widths: dict[str, int] | None = None  # for a typedef of, or a variable of, a packed struct or union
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
        driver_id: str | None = None,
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

    @property
    def whole_width(self) -> int | None:
        """The width of the whole declared object: `bit_width` times every unpacked dimension, or None when
        one is unknown. `bit_width` alone is the width of one element of an unpacked array."""
        if not isinstance(self.bit_width, int):
            return None
        total = self.bit_width
        for dimension_width in self.unpacked_dimension_widths:
            if not isinstance(dimension_width, int):
                return None
            total *= dimension_width
        return total

    @property
    def may_have_unseen_driver(self) -> bool:
        """A driver may exist that this file cannot see: the symbol is wired into a port connection whose
        direction is not known, or is a member of an interface whose users are not visible. A rule that
        needs a driver to report a missing one leaves such a symbol alone."""
        return self.in_unclassified_port_connection or self.is_unobserved_interface_member

    @property
    def driver_evidence(self) -> DriverEvidence:
        """The one answer to "who drives this symbol", for a rule to test instead of combining
        `is_written`, `is_driven_by_instance` and `may_have_unseen_driver` itself."""
        if self.may_have_unseen_driver:
            return DriverEvidence.UNSEEN
        if self.is_driven_by_instance:
            return DriverEvidence.INSTANCE
        if self.is_written:
            return DriverEvidence.WRITTEN
        return DriverEvidence.NONE

    @property
    def is_unobserved_interface_member(self) -> bool:
        """Declared inside an `interface` whose users are not visible in this file. Its drivers and
        readers are the modules that connect to it, so a missing driver here is not established."""
        interface = self.scope.enclosing_interface() if self.scope is not None else None
        return interface is not None and not interface.has_visible_interface_users

    @property
    def is_compile_time_constant(self) -> bool:
        """True for a parameter, localparam or enum member: a value fixed at elaboration, so its declared
        width and range do not bound how it is used."""
        return self.kind.is_compile_time_constant or self.is_constant or self.is_localparam

    @property
    def is_declared(self) -> bool:
        return bool(self.declarations)

    @property
    def is_intentionally_unused(self) -> bool:
        """True when the name carries the `unused` marker (`unused_sig`, `data_unused`) that
        designers use for signals kept on purpose without a reader."""
        return "unused" in self.name.lower()

    def is_explicit_kind(self, kind: SymbolKind) -> bool:
        """True when this is a genuine, explicitly-declared symbol of `kind`.

        Filters out declaration-less placeholder symbols --
        the entry guard most symbol rules need before applying their own
        condition (e.g. `sym.is_explicit_kind(SymbolKind.VARIABLE)` for
        `NO_UNDRIVEN_OUTPUT_PORT`/`READ_BEFORE_WRITE`/etc.,
        `sym.is_explicit_kind(SymbolKind.PARAMETER)` for `NO_UNUSED_PARAMETER`).
        """
        return self.kind == kind and self.is_declared

    def has_sequential_driver(self, symbol_table: "SymbolTable | None" = None) -> bool:
        """True if the symbol has any non-blocking write or write within a sequential/clocked block."""
        for event in self.use_events:
            if not event.get("write"):
                continue
            if event.get("is_nonblocking_write"):
                return True
            driver_id = event.get("driver_id")
            if driver_id is not None:
                if str(driver_id).startswith("clocking:"):
                    return True
                if symbol_table is not None and symbol_table.driver_kind(driver_id) is DriverKind.SEQUENTIAL:
                    return True
        return False

    def is_persistent_state(self, symbol_table: "SymbolTable | None" = None) -> bool:
        """True if the symbol holds persistent state across evaluation steps/clock cycles."""
        if self.has_declaration_initializer:
            return True
        return self.has_sequential_driver(symbol_table)

    @property
    def is_array(self) -> bool:
        """True if the symbol is declared with unpacked dimensions."""
        return bool(self.unpacked_dimensions or self.unpacked_dimension_widths)

