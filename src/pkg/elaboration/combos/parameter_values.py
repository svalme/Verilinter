"""Reading the compiler's spelling of a parameter value."""
from __future__ import annotations

_BASES = {"b": 2, "o": 8, "d": 10, "h": 16}


def parameter_integer(text: str) -> int | None:
    """The integer a combination's parameter has, read from the compiler's spelling of the value (`7`, `32'd5`, `-32'sd3`, `1'b0`,
    `8'hFF`); None for a value that is not an integer (a string, a real, a value with unknown bits, a parameter that was given no
    value)."""
    negative = text.startswith("-")
    body = text.lstrip("-")
    try:
        if "'" not in body:
            value = int(body)
        else:
            rest = body.split("'", 1)[1]
            rest = rest[1:] if rest[:1] in ("s", "S") else rest
            base = _BASES.get(rest[:1].lower())
            if base is None:
                return None
            value = int(rest[1:].replace("_", ""), base)
    except ValueError:
        return None
    return -value if negative else value
