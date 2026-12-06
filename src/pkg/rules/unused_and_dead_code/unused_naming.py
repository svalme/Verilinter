"""Naming convention policy shared by unused-symbol lint rules."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...semantic.symbol import Symbol


def is_intentionally_unused(symbol: Symbol) -> bool:
    """True when the name carries the `unused` marker (`unused_sig`, `data_unused`) that
    designers use for signals kept on purpose without a reader."""
    return "unused" in symbol.name.lower()
