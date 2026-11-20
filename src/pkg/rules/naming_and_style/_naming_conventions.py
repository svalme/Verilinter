import re

_LOWER_SNAKE_CASE_RE = re.compile(r"[a-z][a-z0-9_]*$")
_UPPER_SNAKE_CASE_RE = re.compile(r"[A-Z][A-Z0-9_]*$")


def is_lower_snake_case(name: str) -> bool:
    return bool(_LOWER_SNAKE_CASE_RE.match(name))


def is_upper_snake_case(name: str) -> bool:
    return bool(_UPPER_SNAKE_CASE_RE.match(name))


# The suffix a port name carries for its direction: one table for every naming rule that looks at a port name.
PORT_DIRECTION_SUFFIX_BY_DIRECTION = {"input": "_i", "output": "_o", "inout": "_io"}


def without_port_direction_suffix(name: str, direction: str | None) -> str:
    """`name` with the direction suffix of a port of this direction taken off, when it ends with it."""
    suffix = PORT_DIRECTION_SUFFIX_BY_DIRECTION.get(direction or "")
    if suffix is not None and name.endswith(suffix) and len(name) > len(suffix):
        return name[: -len(suffix)]
    return name
