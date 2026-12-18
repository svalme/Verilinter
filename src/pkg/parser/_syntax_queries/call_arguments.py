"""The arguments of a call of a function or task, as the syntax writes them: ordered, named or left empty."""
from __future__ import annotations

from ..node_access import kind_of
from ..syntax_kinds import (
    ARGUMENT_LIST_KIND,
    EMPTY_ARGUMENT_KIND,
    NAMED_ARGUMENT_KIND,
    ORDERED_ARGUMENT_KIND,
    SYSTEM_NAME_KIND,
)


def invocation_callee(raw: object) -> object | None:
    """The name a call is made on (`f` of `f(a)`, `pk::f` of `pk::f(a)`), or None when the call has none."""
    return getattr(raw, "left", None)


def is_system_invocation(raw: object) -> bool:
    """Whether the call is of a system function or task (`$clog2(x)`)."""
    return kind_of(invocation_callee(raw)) == SYSTEM_NAME_KIND


def invocation_argument_items(raw: object) -> list[object]:
    """The arguments of a call in the order written, an empty position (`f(, x)`) included and the commas left out, so the
    position of an item is the position of the formal it stands for. A call with no argument list gives `[]`."""
    arguments = getattr(raw, "arguments", None)
    if kind_of(arguments) != ARGUMENT_LIST_KIND:
        return []
    return [item for item in getattr(arguments, "parameters", ()) if kind_of(item) in (ORDERED_ARGUMENT_KIND, NAMED_ARGUMENT_KIND, EMPTY_ARGUMENT_KIND)]


def named_argument_name(raw: object) -> str | None:
    """The formal a named argument (`.a(x)`) names."""
    value = getattr(getattr(raw, "name", None), "value", None)
    return value if isinstance(value, str) and value else None


def argument_expression(raw: object) -> object | None:
    """The expression an ordered or named argument passes, or None for an empty position and for `.a()`."""
    return getattr(raw, "expr", None)
