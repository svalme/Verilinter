"""The sites of division and modulo, recorded from one file's syntax for a later judgment.

A site keeps what is local to the file: where the operation is and the shape of its divisor (`width_shapes.builder`). The value
of the divisor comes from the elaborated design when the site is judged, so a divisor that names a parameter or a localparam
is judged on each instance. A divisor with no shape is not recorded: no instance could decide it.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...source_keys.keys import ModuleKey, SourcePosition
from ...source_keys.payloads import module_from_payload, module_to_payload, position_from_payload, position_to_payload
from ..assignments.width_sites import WidthSiteFamily
from ..expressions.width_shapes.model import ExprShape, Leaf, shape_from_payload, shape_to_payload
from ..expressions.width_shapes.leaves import leaves_of


@dataclass(frozen=True)
class DivModSite:
    """One `/` or `%`. `operator_offset` tells apart operations that start at the same place (`a / b / c`), as for a shift."""

    position: SourcePosition
    module: ModuleKey | None
    divisor: ExprShape
    text: Leaf  # the whole divisor as written: the compiler's entry for it says whether the instance elaborates the site
    operator_offset: int | None = None

    @property
    def order(self) -> tuple[str, int, tuple[str, int, int, int], int]:
        return (
            self.position.path,
            self.position.offset,
            self.position.origin or ("", 0, 0, 0),
            -1 if self.operator_offset is None else self.operator_offset,
        )

    def leaves(self) -> list[Leaf]:
        """Every leaf the judgment of the site looks up: the divisor as written, which says whether the instance elaborates the
        site, and the leaves of its shape."""
        return [self.text, *leaves_of(self.divisor)]

    def to_payload(self) -> dict:
        return {
            "family": WidthSiteFamily.DIV_MOD,
            **position_to_payload(self.position),
            "module": None if self.module is None else module_to_payload(self.module),
            "operator_offset": self.operator_offset,
            "divisor": shape_to_payload(self.divisor),
            "text": [self.text.path, list(self.text.span), self.text.call_site and list(self.text.call_site)],
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "DivModSite":
        """Raises ValueError for another family or a malformed payload."""
        try:
            if WidthSiteFamily(payload["family"]) is not WidthSiteFamily.DIV_MOD:
                raise ValueError("not a division site")
            module = payload["module"]
            offset = payload["operator_offset"]
            path, span, call_site = payload["text"]
            text = Leaf(str(path), (int(span[0]), int(span[1])), False, None if call_site is None else (str(call_site[0]), int(call_site[1])))
            return cls(
                position_from_payload(payload),
                None if module is None else module_from_payload(module),
                shape_from_payload(payload["divisor"]),
                text,
                None if offset is None else int(offset),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"division site payload is malformed: {error}") from error
