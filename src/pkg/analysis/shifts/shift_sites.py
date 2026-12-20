"""The width-check sites of shift expressions, recorded from one file's syntax for a later judgment.

A site keeps what is local to the file: where the shift is, the shape of the shifted operand and the shape of the amount
(`width_shapes.builder`). The width of the shifted operand and the value of the amount come from the elaborated design when the
site is judged, so a module that other files instantiate with other parameters is judged on each instance.

A shift whose operand or amount has no shape is not recorded: the judgment could not decide it in any instance.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...source_keys.keys import ModuleKey, SourcePosition
from ...source_keys.payloads import module_from_payload, module_to_payload, position_from_payload, position_to_payload
from ..assignments.width_sites import WidthSiteFamily
from ..expressions.width_shapes.leaves import leaves_of
from ..expressions.width_shapes.model import ExprShape, Leaf, shape_from_payload, shape_to_payload


@dataclass(frozen=True)
class ShiftWidthSite:
    """One shift expression, ready to be judged against an elaborated design.

    `operator_offset` is the offset of the operator token for text no macro wrote: `a << 1 << 2` is two shifts that start at
    the same place, and the operator tells them apart. For text a macro wrote the place the macro body wrote the operator is
    already part of the position, so it is None.
    """

    position: SourcePosition
    module: ModuleKey | None
    operand: ExprShape  # the shifted operand
    amount: ExprShape
    operator_offset: int | None = None

    @property
    def order(self) -> tuple[str, int, tuple[str, int, int, int], int]:
        """Where the site sorts among the sites of one file, so their order does not depend on the walk."""
        return (
            self.position.path,
            self.position.offset,
            self.position.origin or ("", 0, 0, 0),
            -1 if self.operator_offset is None else self.operator_offset,
        )

    def leaves(self) -> list[Leaf]:
        """Every leaf the judgment of the site looks up: the leaves of the shifted operand and of the amount."""
        return leaves_of(self.operand) + leaves_of(self.amount)

    def to_payload(self) -> dict:
        return {
            "family": WidthSiteFamily.SHIFT,
            **position_to_payload(self.position),
            "module": None if self.module is None else module_to_payload(self.module),
            "operator_offset": self.operator_offset,
            "operand": shape_to_payload(self.operand),
            "amount": shape_to_payload(self.amount),
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "ShiftWidthSite":
        """Rebuild a site from `to_payload` data. Raises ValueError for another family or a malformed payload."""
        try:
            if WidthSiteFamily(payload["family"]) is not WidthSiteFamily.SHIFT:
                raise ValueError("not a shift site")
            module = payload["module"]
            offset = payload["operator_offset"]
            return cls(
                position_from_payload(payload),
                None if module is None else module_from_payload(module),
                shape_from_payload(payload["operand"]),
                shape_from_payload(payload["amount"]),
                None if offset is None else int(offset),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"shift width site payload is malformed: {error}") from error
