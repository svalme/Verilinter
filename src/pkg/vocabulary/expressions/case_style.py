from __future__ import annotations

from enum import StrEnum


class CaseStyle(StrEnum):
    """How a case statement compares an item with the selector, which decides which bits of an item are wildcards."""

    CASE = "case"  # exact: an x or z bit matches only an x or z bit
    CASEZ = "casez"  # a z or ? bit of an item matches any bit
    CASEX = "casex"  # an x, z or ? bit of an item matches any bit
    INSIDE = "inside"  # a `case ... inside`: an x, z or ? bit of an item matches any bit, and an item can be a range
