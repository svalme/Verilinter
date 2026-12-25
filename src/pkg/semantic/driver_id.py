"""Who owns a write: the identity of a procedural block, a continuous assign, an instance output port or a clocking block.

A use event records the id of the driver that made the write, and two writes belong to one driver exactly when their ids are
equal. An id is a frozen record of what names the driver, so no code parses a text to learn which kind of driver it is or
which instance and port it names. Turning an id into stored data and back is the work of `symbol_serialization.py`."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class DriverIdKind(StrEnum):
    """The kinds of driver id. The values are what the store holds under `type`."""

    BLOCK = "block"
    INSTANCE = "instance"
    CLOCKING = "clocking"


@dataclass(frozen=True)
class BlockDriverId:
    """A procedural block or continuous assign: its syntax kind and where it starts."""

    syntax_kind: str
    file: str
    line: int
    col: int


@dataclass(frozen=True)
class InstanceDriverId:
    """An output port of an instance: where the instance starts, its name and the port's name."""

    file: str
    line: int
    col: int
    instance_name: str
    port_name: str


@dataclass(frozen=True)
class ClockingDriverId:
    """A clocking block: where it starts. Its outputs write the signals it names."""

    file: str
    line: int
    col: int


DriverId = BlockDriverId | InstanceDriverId | ClockingDriverId
