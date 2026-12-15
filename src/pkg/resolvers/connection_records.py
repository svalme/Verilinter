"""One `ConnectionRecord` per port of each instance, built once after every file has been merged.

The records pair the child module's ports with what the instance connects to them, so a rule reads the pair
instead of matching names and positions itself. Named, positional, `.name` and `.*` connections are all
expanded here. The widths of a connection are not here: the port connection rules read them from the elaborated
design (`port_connection_stage2.py`)."""
from __future__ import annotations

from ..semantic.models import ConnectionRecord, InstanceRecord, PortConnection
from ..vocabulary.symbols.binding_style import POSITIONAL_STYLES, BindingStyle, InstanceConnectionStyle
from .module_resolver import ModuleResolver
from ..semantic.symbol import Symbol
from ..semantic.symbol_table import SymbolTable


def _child_ports(symbol_table: SymbolTable, instance: InstanceRecord) -> list[Symbol] | None:
    """The child's port symbols in declaration order, or None when the child module is declared in no input file."""
    return ModuleResolver(symbol_table).port_symbols(instance.child_module)


def _record(
    instance: InstanceRecord,
    port_name: str | None,
    port: Symbol | None,
    connection: PortConnection | None,
    implicit: bool,
    child_known: bool = True,
) -> ConnectionRecord:
    return ConnectionRecord(
        instance=instance,
        port_name=port_name,
        direction=port.port_direction if port is not None else None,
        port=port,
        connection=connection,
        implicit=implicit,
        child_known=child_known,
    )


def build_connection_records(symbol_table: SymbolTable, instance: InstanceRecord) -> list[ConnectionRecord]:
    ports = _child_ports(symbol_table, instance)
    records: list[ConnectionRecord] = []

    named = [conn for conn in instance.connections if conn.get("kind") == BindingStyle.NAMED]
    ordered = [conn for conn in instance.connections if conn.get("kind") in POSITIONAL_STYLES]
    use_named = instance.connection_style is InstanceConnectionStyle.NAMED
    wildcard = any(conn.get("kind") == BindingStyle.WILDCARD for conn in instance.connections)

    if ports is None:
        for conn in named:
            records.append(_record(instance, conn.get("port_name"), None, conn, False, child_known=False))
        for conn in ordered:
            records.append(_record(instance, None, None, conn, False, child_known=False))
        return records

    if use_named:
        by_port: dict[str, list[PortConnection]] = {}
        for conn in named:
            by_port.setdefault(str(conn.get("port_name")), []).append(conn)
        for port in ports:
            matched = by_port.pop(port.name, [])
            if not matched:
                records.append(_record(instance, port.name, port, None, wildcard))
            records.extend(_record(instance, port.name, port, conn, False) for conn in matched)
        for name, conns in by_port.items():
            records.extend(_record(instance, name, None, conn, False) for conn in conns)
        return records

    for index, port in enumerate(ports):
        conn = ordered[index] if index < len(ordered) else None
        records.append(_record(instance, port.name, port, conn, conn is None and wildcard))
    records.extend(_record(instance, None, None, conn, False) for conn in ordered[len(ports):])
    return records


def resolve_connections(symbol_table: SymbolTable) -> None:
    """Build the connection records of every instance in the table and keep them on the instance."""
    for instance in symbol_table.instantiations:
        instance.connection_records = build_connection_records(symbol_table, instance)


def connection_records_of(symbol_table: SymbolTable, instance: InstanceRecord | dict) -> list[ConnectionRecord]:
    """The connection records of an instance: the ones built after the merge, or, for an instance registered
    in a table that was never merged (a hand-built table), the ones the same builder gives now."""
    record_instance = InstanceRecord.from_dict(instance)
    if not record_instance.connection_records:
        record_instance.connection_records = build_connection_records(symbol_table, record_instance)
    return record_instance.connection_records
