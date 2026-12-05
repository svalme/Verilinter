"""The direction of a port or of a task or function argument."""
from __future__ import annotations

from enum import StrEnum


class PortDirection(StrEnum):
    """The values are the strings the records have always stored, so a stored record and a plain string compare equal."""

    INPUT = "input"
    OUTPUT = "output"
    INOUT = "inout"
    REF = "ref"  # a task or function argument passed by reference


# The directions through which a port can be written from outside the module it belongs to.
DRIVING_DIRECTIONS = frozenset({PortDirection.OUTPUT, PortDirection.INOUT})
# The directions through which a module reads its port.
READING_DIRECTIONS = frozenset({PortDirection.INPUT, PortDirection.INOUT, PortDirection.REF})


def stored_port_direction(value: str | None) -> PortDirection | None:
    """The direction in stored text (`None` for a port with no direction keyword). An unknown text is rejected."""
    return None if value is None else PortDirection(value)
