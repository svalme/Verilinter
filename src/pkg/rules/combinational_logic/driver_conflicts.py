"""The pairs of drivers of one variable that can write the same bits at once, and what the language says about each."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from ...parser.syntax import is_mutually_exclusive_branch_pair
from ...resolvers.driver_resolver import DriverResolver
from ...semantic.driver_id import ClockingDriverId, DriverId
from ...semantic.driver_kind import DriverKind
from ...semantic.symbol import Symbol, UseEvent
from ...vocabulary.symbols.symbol_kind import SymbolKind
from ...semantic.symbol_table import SymbolTable
from ...semantic.write_region import regions_may_overlap
from ...vocabulary.symbols.storage_kind import StorageKind
from ...vocabulary.findings.location import Location

_PLAIN_PROCEDURAL_KINDS = (DriverKind.INITIAL, DriverKind.SEQUENTIAL, DriverKind.COMBINATIONAL, DriverKind.ALWAYS)


class ConflictKind(Enum):
    ILLEGAL = "illegal"  # the language rules the pair out
    UNORDERED = "unordered"  # the language allows the pair and gives the writes no order
    RESOLVED = "resolved"  # two continuous drivers of a signal that is not known to be a variable: a net resolves them


@dataclass(frozen=True)
class DriverConflict:
    relation: ConflictKind
    symbol: Symbol
    first_driver_location: Location
    second_write: UseEvent


def driver_conflicts(symbol_table: SymbolTable) -> list[DriverConflict]:
    """For each variable, the first conflicting pair of drivers of each kind, in the order the walk met them.

    Two drivers conflict only if they can both apply at once to the same bits. A pair confined to mutually
    exclusive `if`/`else` branches (most commonly a `generate if (PARAM) ... else ...` choice) is never
    simultaneously live, and writes to provably disjoint parts of the variable (`v[0]` and `v[1]`) do not drive
    the same bits."""
    resolver = DriverResolver(symbol_table)
    found: list[DriverConflict] = []
    for scope in symbol_table.scopes:
        for sym in scope.symbols.values():
            if not sym.is_explicit_kind(SymbolKind.VARIABLE):
                continue
            # An instance's output port is judged by INSTANCE_OUTPUT_DRIVER_CONFLICT and
            # MULTIPLE_INSTANCE_DRIVER_CONFLICT, so it is not counted twice here.
            drivers = resolver.drivers(sym, instance=False, located=True)
            if len(drivers) <= 1:
                continue
            writes_by_driver = {driver.id: list(driver.events) for driver in drivers}
            locations = {driver.id: driver.location for driver in drivers}
            ordered = list(writes_by_driver)
            reported: set[ConflictKind] = set()
            for i, first_id in enumerate(ordered):
                for other_id in ordered[i + 1 :]:
                    if _driver_pair_is_legal(sym, first_id, other_id, resolver):
                        continue
                    second = _first_conflicting_write(writes_by_driver[first_id], writes_by_driver[other_id])
                    if second is None:
                        continue
                    relation = _conflict_kind(sym, first_id, other_id, resolver)
                    if relation not in reported:
                        reported.add(relation)
                        found.append(DriverConflict(relation, sym, locations[first_id], second))  # type: ignore[arg-type]
    return found


def _conflict_kind(sym: Symbol, first_id: DriverId, other_id: DriverId, resolver: DriverResolver) -> ConflictKind:
    """`RESOLVED` when both drivers are continuous and the signal is not known to be a variable (a net resolves its
    drivers). `UNORDERED` when both drivers are plain procedural blocks (an `initial` block or an `always` block that is not
    `always_comb`, `always_ff` or `always_latch`): the language allows them to write one variable and gives the
    writes no order. Any other pair is `ILLEGAL`: a continuous assign beside another driver, a checked always block
    beside any other process, and every pair this classification does not know (a `final` block, a clocking
    output) stay with the rule that reports an illegal pair."""
    if resolver.resolves_drivers(sym, first_id, other_id):
        return ConflictKind.RESOLVED
    for driver_id in (first_id, other_id):
        if resolver.is_checked_always(driver_id) or resolver.kind_of(driver_id) not in _PLAIN_PROCEDURAL_KINDS:
            return ConflictKind.ILLEGAL
    return ConflictKind.UNORDERED


def _driver_pair_is_legal(sym: Symbol, first_id: DriverId, other_id: DriverId, resolver: DriverResolver) -> bool:
    """Whether a pair of drivers is legal because of what one of them is, a task body or a clocking block output.

    A clocking block output conflicts only with a continuous assignment to a variable: two clocking blocks
    driving one signal, a procedural write beside a clocking output, and any driver beside a clocking output
    on a net are legal (the last write wins, or the net resolves its drivers)."""
    first_task = resolver.kind_of(first_id) is DriverKind.TASK
    other_task = resolver.kind_of(other_id) is DriverKind.TASK
    if first_task or other_task:
        # A task body's writes belong to the task, which any process may call, so a task driver conflicts
        # only with a continuous assignment (a mixture the language rules out wherever the write sits).
        counterpart = resolver.kind_of(other_id if first_task else first_id)
        return counterpart is None or not counterpart.is_continuous
    first_clocking, other_clocking = isinstance(first_id, ClockingDriverId), isinstance(other_id, ClockingDriverId)
    if not (first_clocking or other_clocking):
        return False
    if first_clocking and other_clocking:
        return True
    if sym.storage_kind is StorageKind.NET:
        return True
    kind = resolver.kind_of(other_id if first_clocking else first_id)
    return kind is not None and not kind.is_continuous


def _first_conflicting_write(first_writes: list[UseEvent], other_writes: list[UseEvent]) -> UseEvent | None:
    """The first write of the other driver that can drive the same bits at the same time as a write of the first."""
    for other in other_writes:
        for earlier in first_writes:
            if regions_may_overlap(
                earlier.get("write_region", ()), other.get("write_region", ()), distinct_members_disjoint=True
            ) and not is_mutually_exclusive_branch_pair(
                earlier.get("branch_signature", ()), other.get("branch_signature", ())
            ):
                return other
    return None
