"""How an instance binds a port or a parameter: by name, by position, by wildcard, or with an empty position."""
from __future__ import annotations

from enum import StrEnum


class BindingStyle(StrEnum):
    """The one way a port connection or a parameter override is written. The values are the strings the records have
    always stored, so a stored record and a plain string still compare equal."""

    NAMED = "named"  # `.port(expr)` and `#(.P(value))`
    ORDERED = "ordered"  # `(expr, ...)` and `#(value, ...)`
    WILDCARD = "wildcard"  # `.*`, for a port connection only
    EMPTY = "empty"  # an empty position of a port list, as in `(a, , b)`, for a port connection only


# The styles that bind by position: an empty position still takes the place of one port.
POSITIONAL_STYLES = frozenset({BindingStyle.ORDERED, BindingStyle.EMPTY})
