"""Whether a declared signal is a net or a variable."""
from __future__ import annotations

from enum import StrEnum


class StorageKind(StrEnum):
    """The values are the strings the symbols have always stored. A net resolves several continuous drivers; a variable
    accepts one continuous driver and no mixture of continuous and procedural writes."""

    NET = "net"
    VARIABLE = "variable"
