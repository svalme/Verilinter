"""The width sites of indexed part selects (`a[base +: w]`, `a[base -: w]`): where the select is and where its width is written.

The language needs the width to be a constant that is positive. Whether a width written with a parameter is, is a fact of
each elaborated instance, so a site keeps only the place of the width; the instances in which the compiler rejected that
place are read from the elaborated design when the site is judged.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...source_keys.keys import ModuleKey, SourcePosition
from ...source_keys.payloads import module_from_payload, module_to_payload, position_from_payload, position_to_payload
from ..assignments.width_sites import WidthSiteFamily
from ..expressions.width_shapes.model import Leaf


@dataclass(frozen=True)
class PartSelectWidthSite:
    position: SourcePosition
    module: ModuleKey | None
    width: Leaf  # the text of the width expression: a rejected width lies inside it

    @property
    def order(self) -> tuple[str, int, tuple[str, int, int, int]]:
        return (self.position.path, self.position.offset, self.position.origin or ("", 0, 0, 0))

    def leaves(self) -> list[Leaf]:
        """No leaf is looked up: Stage 2 reads where the compiler rejected the width, not a value."""
        return []

    def to_payload(self) -> dict:
        return {
            "family": WidthSiteFamily.PART_SELECT_WIDTH,
            **position_to_payload(self.position),
            "module": None if self.module is None else module_to_payload(self.module),
            "width": [self.width.path, list(self.width.span), self.width.call_site and list(self.width.call_site)],
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "PartSelectWidthSite":
        """Raises ValueError for another family or a malformed payload."""
        try:
            if WidthSiteFamily(payload["family"]) is not WidthSiteFamily.PART_SELECT_WIDTH:
                raise ValueError("not a part select width site")
            module = payload["module"]
            path, span, call_site = payload["width"]
            width = Leaf(str(path), (int(span[0]), int(span[1])), False, None if call_site is None else (str(call_site[0]), int(call_site[1])))
            return cls(position_from_payload(payload), None if module is None else module_from_payload(module), width)
        except (KeyError, TypeError, ValueError, IndexError) as error:
            raise ValueError(f"part select width site payload is malformed: {error}") from error
