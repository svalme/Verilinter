"""The width-check sites of comparisons, recorded from one file's syntax for a later width judgment.

A site keeps what is local to the file: where the comparison is, the operator, and for each operand its shape
(`width_shapes.builder`) and the facts about the operand that the comparison rules read and that need no elaborated width:
what kind of operand it is, the value of a literal, whether it names a constant no instance can override, and whether it
is a loop variable that never goes negative. The widths, signs and constants of the operands come from the elaborated
design when the sites are judged, so a module that other files instantiate with other parameters is judged on each
instance.

A side whose shape is unknown (`None`) is still recorded, so the judgment can say it could not decide.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from ...source_keys.keys import ModuleKey, SourcePosition
from ...source_keys.payloads import module_from_payload, module_to_payload, position_from_payload, position_to_payload
from ...vocabulary.expressions.operand_kind import OperandKind
from ..assignments.width_sites import WidthSiteFamily
from ..expressions.width_shapes.leaves import leaves_of
from ..expressions.width_shapes.model import ExprShape, Leaf, shape_from_payload, shape_to_payload


class ComparisonOperator(StrEnum):
    """The comparison operators, as written."""

    EQUAL = "=="
    NOT_EQUAL = "!="
    CASE_EQUAL = "==="
    CASE_NOT_EQUAL = "!=="
    WILDCARD_EQUAL = "==?"
    WILDCARD_NOT_EQUAL = "!=?"
    LESS = "<"
    LESS_EQUAL = "<="
    GREATER = ">"
    GREATER_EQUAL = ">="

    @property
    def is_relational(self) -> bool:
        return self in RELATIONAL_OPERATORS


RELATIONAL_OPERATORS = frozenset(
    {ComparisonOperator.LESS, ComparisonOperator.LESS_EQUAL, ComparisonOperator.GREATER, ComparisonOperator.GREATER_EQUAL}
)


@dataclass(frozen=True)
class ComparisonOperand:
    """One side of a comparison: its shape and what the syntax and the declarations say about it."""

    shape: ExprShape | None
    kind: OperandKind
    value: int | None = None  # the number of a literal, None for any other kind
    is_fixed_constant: bool = False  # a localparam or enum member: no instance can override it
    is_non_negative_loop_variable: bool = False  # a loop variable that starts at 0 or more and only counts up

    def to_payload(self) -> dict:
        return {
            "shape": None if self.shape is None else shape_to_payload(self.shape),
            "kind": str(self.kind),
            "value": self.value,
            "is_fixed_constant": self.is_fixed_constant,
            "is_non_negative_loop_variable": self.is_non_negative_loop_variable,
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "ComparisonOperand":
        shape = payload["shape"]
        value = payload["value"]
        return cls(
            None if shape is None else shape_from_payload(shape),
            OperandKind(payload["kind"]),
            None if value is None else int(value),
            bool(payload["is_fixed_constant"]),
            bool(payload["is_non_negative_loop_variable"]),
        )


@dataclass(frozen=True)
class ComparisonWidthSite:
    """One comparison, ready to be judged against an elaborated design.

    `operator_offset` is the offset of the operator token for text no macro wrote: `a < b < c` is two comparisons that start
    at the same place and have the same operator, and the operator tells them apart. For text a macro wrote the place the
    macro body wrote the operator is already part of the position, so it is None.
    """

    position: SourcePosition
    module: ModuleKey | None
    operator: ComparisonOperator
    left: ComparisonOperand
    right: ComparisonOperand
    operator_offset: int | None = None

    @property
    def order(self) -> tuple[str, int, tuple[str, int, int, int], int, str]:
        """Where the site sorts among the sites of one file, so their order does not depend on the walk."""
        return (
            self.position.path,
            self.position.offset,
            self.position.origin or ("", 0, 0, 0),
            -1 if self.operator_offset is None else self.operator_offset,
            str(self.operator),
        )

    def leaves(self) -> list[Leaf]:
        """Every leaf the judgment of the site looks up: the leaves of each operand that has a shape."""
        return [leaf for operand in (self.left, self.right) if operand.shape is not None for leaf in leaves_of(operand.shape)]

    def to_payload(self) -> dict:
        return {
            "family": WidthSiteFamily.COMPARISON,
            **position_to_payload(self.position),
            "module": None if self.module is None else module_to_payload(self.module),
            "operator": str(self.operator),
            "operator_offset": self.operator_offset,
            "left": self.left.to_payload(),
            "right": self.right.to_payload(),
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "ComparisonWidthSite":
        """Rebuild a site from `to_payload` data. Raises ValueError for another family or a malformed payload."""
        try:
            if WidthSiteFamily(payload["family"]) is not WidthSiteFamily.COMPARISON:
                raise ValueError("not a comparison site")
            module = payload["module"]
            offset = payload["operator_offset"]
            return cls(
                position_from_payload(payload),
                None if module is None else module_from_payload(module),
                ComparisonOperator(payload["operator"]),
                ComparisonOperand.from_payload(payload["left"]),
                ComparisonOperand.from_payload(payload["right"]),
                None if offset is None else int(offset),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"comparison width site payload is malformed: {error}") from error
