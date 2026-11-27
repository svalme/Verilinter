"""The writes to an input port of a module, split by what the port is: a variable port rejects every write, a net
port is coerced to an inout port by a continuous write."""
from __future__ import annotations

from dataclasses import dataclass

from ....resolvers.driver_resolver import write_events
from ....semantic.scope_kinds import SUBROUTINE_SCOPE_KINDS
from ....semantic.symbol_kind import SymbolKind
from ....semantic.symbol_table import SymbolTable
from ....vnodes.base_vnode import Location


@dataclass(frozen=True)
class InputPortWrite:
    name: str
    is_variable: bool  # the declaration says the port is a variable; a net or an unknown kind is False
    location: Location


def input_port_writes(symbol_table: SymbolTable) -> list[InputPortWrite]:
    """The first write to each input port of a module. Input formals of a subroutine are local copies and may be
    assigned, so they are left out."""
    found: list[InputPortWrite] = []
    for scope in symbol_table.scopes:
        if scope.kind in SUBROUTINE_SCOPE_KINDS:
            continue
        for sym in scope.symbols.values():
            if not sym.is_explicit_kind(SymbolKind.VARIABLE) or sym.port_direction != "input":
                continue
            for event in write_events(sym):
                found.append(InputPortWrite(sym.name, sym.storage_kind == "variable", event.get("location") or {}))
                break
    return found
