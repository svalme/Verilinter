"""The conflicts between an instance's output port and another driver of the signal it connects to, and what the
language says about each: a variable accepts one continuous driver and no other writer, so a second driver is ruled
out; a net resolves its continuous drivers, so two of them are legal."""
from __future__ import annotations

from dataclasses import dataclass

from ....parser.syntax import is_mutually_exclusive_branch_pair
from ....resolvers.driver_resolver import DriverResolver
from ....semantic.driver_id import InstanceDriverId
from ....semantic.scope import Scope, enclosing_module_scope
from ....semantic.symbol import UseEvent
from ....vocabulary.symbols.symbol_kind import SymbolKind
from ....semantic.symbol_table import SymbolTable
from ....semantic.write_region import regions_may_overlap
from ....vocabulary.findings.location import Location


@dataclass(frozen=True)
class InstanceConflict:
    ruled_out: bool  # the language rejects the drivers together (the signal is a variable, or a writer is procedural)
    message: str
    location: Location


def _module_name(scope: Scope | None) -> str:
    module = enclosing_module_scope(scope)
    return module.name if module is not None else ""


def _overlap(first: UseEvent, other: UseEvent) -> bool:
    return regions_may_overlap(
        first.get("write_region", ()), other.get("write_region", ()), distinct_members_disjoint=True
    ) and not is_mutually_exclusive_branch_pair(first.get("branch_signature", ()), other.get("branch_signature", ()))


def _instance_key(event: UseEvent) -> tuple[object, object, object]:
    location = event.get("driver_location") or {}
    return (location.get("file"), location.get("line"), location.get("col"))


def instance_output_conflicts(symbol_table: SymbolTable) -> list[InstanceConflict]:
    """An instance's output or inout port drives a signal that something else in the module also writes.

    Reads the write events that `apply_instance_port_effects` gives the signal, so the signal is the one the
    connection names in the scope the instance sits in (a wire inside a generate block is not the module-level
    wire of the same name). A write confined to a `generate if`/`else` branch mutually exclusive with this
    instantiation's own branch can never coexist with the connection; only a write that can coexist counts."""
    found: list[InstanceConflict] = []
    drivers = DriverResolver(symbol_table)
    for scope in symbol_table.scopes:
        for sym in scope.symbols.values():
            if not sym.is_explicit_kind(SymbolKind.VARIABLE):
                continue
            instance_writes = drivers.instance_writes(sym)
            other_writes = drivers.other_writes(sym)
            if not instance_writes or not other_writes:
                continue
            reported: set[InstanceDriverId] = set()
            for event in instance_writes:
                driver_id = event.get("driver_id")
                if not isinstance(driver_id, InstanceDriverId) or driver_id in reported:
                    continue
                coexisting = [other for other in other_writes if _overlap(event, other)]
                if not coexisting:
                    continue
                reported.add(driver_id)
                message = (
                    f"Instance '{driver_id.instance_name}' drives output port '{driver_id.port_name}' "
                    f"onto '{sym.name}', which is also written elsewhere in module "
                    f"'{_module_name(sym.scope)}' -- possible multi-driver conflict"
                )
                ruled_out = not all(
                    drivers.resolves_drivers(sym, driver_id, other.get("driver_id")) for other in coexisting
                )
                found.append(InstanceConflict(ruled_out, message, dict(event.get("driver_location") or {})))
    return found


def multiple_instance_conflicts(symbol_table: SymbolTable) -> list[InstanceConflict]:
    """Two or more instances bind their output or inout ports to the same signal.

    Deliberately scoped to distinct instances: one instance binding two of its own ports to one net is a different
    bug shape."""
    found: list[InstanceConflict] = []
    resolver = DriverResolver(symbol_table)
    for scope in symbol_table.scopes:
        for sym in scope.symbols.values():
            if not sym.is_explicit_kind(SymbolKind.VARIABLE):
                continue
            drivers = {
                driver.id: driver.events[0]
                for driver in resolver.drivers(sym, instance=True)
                if isinstance(driver.id, InstanceDriverId)
            }
            if len(drivers) < 2:
                continue
            ordered = list(drivers.items())
            for index, (driver_id, event) in enumerate(ordered):
                prior = next(
                    (
                        (prior_id, prior_event)
                        for prior_id, prior_event in ordered[:index]
                        if _instance_key(prior_event) != _instance_key(event) and _overlap(prior_event, event)
                    ),
                    None,
                )
                if prior is None:
                    continue
                first = prior[0]
                message = (
                    f"Instance '{driver_id.instance_name}' drives output port '{driver_id.port_name}' "
                    f"onto '{sym.name}', which is also driven by instance "
                    f"'{first.instance_name}' port '{first.port_name}' in module "
                    f"'{_module_name(sym.scope)}' -- possible multi-driver conflict"
                )
                ruled_out = not resolver.resolves_drivers(sym, prior[0], driver_id)
                found.append(InstanceConflict(ruled_out, message, dict(event.get("driver_location") or {})))
    return found
