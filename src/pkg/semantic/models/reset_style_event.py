from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .reset_style import ResetStyle

if TYPE_CHECKING:
    from ...vocabulary.findings.location import Location


@dataclass(frozen=True)
class ResetStyleEvent:
    """The reset a procedural block states, or that it states none, as the symbol table records it for one block.

    `style` is the reset style the block states or implies (`ResetStyle`), None when it has none.
    `is_stated` is true when the code says it at this place, false when it is implied or absent. `evidence` holds the
    names the style rests on. `branches` are the generate branches the block sits in, so two blocks in different
    branches of one construct are not taken to be built together."""

    module_name: str
    style: ResetStyle | None
    is_stated: bool
    evidence: frozenset[str]
    location: Location
    branches: tuple[tuple[str, int], ...] = ()
