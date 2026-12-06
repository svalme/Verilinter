"""Parsing helper for stored port directions (`PortDirection` itself lives in `vocabulary/symbols/port_direction.py`)."""
from __future__ import annotations

from ...vocabulary.symbols.port_direction import PortDirection


def stored_port_direction(value: str | None) -> PortDirection | None:
    """The direction in stored text (`None` for a port with no direction keyword). An unknown text is rejected."""
    return None if value is None else PortDirection(value)
