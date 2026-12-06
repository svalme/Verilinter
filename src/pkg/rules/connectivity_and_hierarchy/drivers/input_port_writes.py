"""The writes to an input port of a module, split by what the language says about the write.

A write to an input port is rejected when the port is a variable (a continuous assignment is implied from outside, so
any assignment inside is illegal) and when the write is procedural (a net cannot be procedurally assigned). A
continuous write to an input port that is a net is accepted: the port is coerced to an inout port, with a warning."""
from __future__ import annotations

from dataclasses import dataclass

from ....resolvers.driver_resolver import DriverResolver, is_declared_default_write, write_events
from ....vocabulary.symbols.port_direction import PortDirection
from ....vocabulary.symbols.scope_kind import SUBROUTINE_SCOPE_KINDS
from ....semantic.symbol import UseEvent
from ....vocabulary.symbols.symbol_kind import SymbolKind
from ....semantic.symbol_table import SymbolTable
from ....vocabulary.symbols.storage_kind import StorageKind
from ....vocabulary.findings.location import Location


@dataclass(frozen=True)
class InputPortWrite:
    name: str
    location: Location


@dataclass(frozen=True)
class InputPortWrites:
    rejected: list[InputPortWrite]  # the language rejects the write
    accepted: list[InputPortWrite]  # the language accepts it (a continuous write to a net, coerced to inout)


def _is_procedural(resolver: DriverResolver, event: UseEvent) -> bool:
    kind = resolver.kind_of(event.get("driver_id"))
    return kind is not None and not kind.is_continuous


def input_port_writes(symbol_table: SymbolTable) -> InputPortWrites:
    """For each input port of a module, the first write the language rejects and the first it accepts. Input
    formals of a subroutine are local copies and may be assigned, so they are left out. A port whose declaration
    does not say it is a variable has only its procedural writes rejected."""
    resolver = DriverResolver(symbol_table)
    rejected: list[InputPortWrite] = []
    accepted: list[InputPortWrite] = []
    for scope in symbol_table.scopes:
        if scope.kind in SUBROUTINE_SCOPE_KINDS:
            continue
        for sym in scope.symbols.values():
            if not sym.is_explicit_kind(SymbolKind.VARIABLE) or sym.port_direction is not PortDirection.INPUT:
                continue
            events = [e for e in write_events(sym) if not is_declared_default_write(sym, e)]
            is_variable = sym.storage_kind is StorageKind.VARIABLE
            first_rejected = next((e for e in events if is_variable or _is_procedural(resolver, e)), None)
            first_accepted = next((e for e in events if not is_variable and not _is_procedural(resolver, e)), None)
            if first_rejected is not None:
                rejected.append(InputPortWrite(sym.name, first_rejected.get("location") or {}))
            if first_accepted is not None:
                accepted.append(InputPortWrite(sym.name, first_accepted.get("location") or {}))
    return InputPortWrites(rejected, accepted)
