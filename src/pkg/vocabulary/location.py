"""Where code is: the place a record, a use or a finding points at."""
from __future__ import annotations

from typing import NotRequired, TypedDict


class Expansion(TypedDict):
    """Where a macro body holds the code a finding is about: the macro, and the place in its body."""

    macro: str
    file: str
    line: int
    col: int


class Location(TypedDict, total=False):
    line: int
    col: int
    file: str
    expansion: NotRequired[Expansion]  # present only when the code was written in a macro body, not at the place reported
