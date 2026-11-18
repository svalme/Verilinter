"""Where the type of a name came from: the author wrote it, the language supplied it, or the value gave it."""
from __future__ import annotations

from enum import StrEnum


class TypeOrigin(StrEnum):
    WRITTEN = "written"  # a type or a range on the declaration (`parameter logic [3:0] N`, `enum logic [3:0] {A, B}`)
    LANGUAGE_DEFAULT = "language_default"  # the language fills in a default (an enum with no base type is `int`, IEEE 1800-2017 6.19)
    FROM_VALUE = "from_value"  # no type and no range: the type is the final value's (`parameter N = 5`, 6.20.2), so an override changes it
