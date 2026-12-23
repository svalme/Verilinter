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
