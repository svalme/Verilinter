"""The key of one arm of a generate construct, the same text in a syntax-only parse and in a compilation."""
from __future__ import annotations

from typing import NamedTuple

from .keys import SourceKey


class GenerateArm(NamedTuple):
    """One arm of a generate construct: the key of the construct's text, and which arm.

    `arm` is 0 for the block of an `if` (the `then`) and for the body of a loop, 1 for the `else`, and the position of the item
    among the items of a `case`. The branches of one construct have the same `construct` and different `arm` numbers."""

    construct: SourceKey
    arm: int


def arm_payload(arm: GenerateArm | None) -> list | None:
    """The arm as plain data for a stored result: `[construct, arm number]`, the construct as its key's fields. This is the shape
    that `dataclasses.asdict` and a round trip through JSON give a `GenerateArm`, so the stored form has one shape however it was made.
    None stands for an arm that has no key."""
    if arm is None:
        return None
    key = arm.construct
    call_site = None if key.call_site is None else list(key.call_site)
    return [{"path": key.path, "start": key.start, "end": key.end, "call_site": call_site}, arm.arm]


def arm_from_payload(parts: GenerateArm | list | tuple | None) -> GenerateArm | None:
    """The arm that `arm_payload` made. An arm that is already a `GenerateArm` is returned as it is."""
    if parts is None:
        return None
    construct, number = parts
    if isinstance(construct, SourceKey):
        return GenerateArm(construct, int(number))
    call_site = construct["call_site"]
    site = None if call_site is None else (str(call_site[0]), int(call_site[1]))
    key = SourceKey(str(construct["path"]), int(construct["start"]), int(construct["end"]), site)
    return GenerateArm(key, int(number))
