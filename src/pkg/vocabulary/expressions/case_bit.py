from __future__ import annotations

from enum import StrEnum


class CaseBit(StrEnum):
    """One bit of a case item written as a literal: a value, an unknown, a high impedance or the `?` that stands for it."""

    ZERO = "0"
    ONE = "1"
    X = "x"
    Z = "z"
    ANY = "?"
