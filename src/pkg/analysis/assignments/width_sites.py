"""The width-check sites of assignments, recorded from one file's syntax for a later width judgment.

A site keeps what is local to the file: where the assignment is, the shape of each side (`width_shape_builder`) and the
syntactic flags the width and signedness rules read. It reads no width. The widths come from the elaborated design
when the sites are judged, so a module that other files instantiate with other parameters is judged on each instance.

A site in a generate branch is recorded whether or not the default parameter values switch the branch off: whether the
branch exists is a fact of each elaborated instance, which the judgment reads from the design.

A side whose shape is unknown (`None`) is still recorded, so the judgment can say it could not decide.
For an initializer (`logic [3:0] x = expr;`) the left side is the declarator's name.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from ...source_keys.keys import ModuleKey, SourceKey, SourcePosition, assignment_anchor, source_position
from ...parser.syntax import has_explicit_signedness_cast, is_sign_neutral_expression
from ...parser.syntax_kinds import SHIFT_ASSIGNMENT_KINDS
from ...parser.node_access import kind_of
from ...semantic.models.assignment_record import AssignmentKind, AssignmentRecord
from ..expressions.width_shape_builder import build_shape, leaf_for_range
from ..expressions.width_shapes import ExprShape, shape_from_payload, shape_to_payload
from .assignment_records import assignment_view


class WidthSiteFamily(StrEnum):
    ASSIGNMENT = "assignment"


@dataclass(frozen=True)
class AssignmentWidthSite:
    """One assignment-like construct, ready to be judged against an elaborated design."""

    position: SourcePosition
    module: ModuleKey | None
    kind: AssignmentKind
    lhs: ExprShape | None
    rhs: ExprShape | None
    has_explicit_signedness_cast: bool
    is_sign_neutral: bool
    lhs_is_concatenation: bool = False  # a concatenation has no declared signedness, so there is none to compare

    @property
    def order(self) -> tuple[str, int, tuple[str, int, int, int], str]:
        """Where the site sorts among the sites of one file, so their order does not depend on the walk."""
        return (self.position.path, self.position.offset, self.position.origin or ("", 0, 0, 0), str(self.kind))

    def to_payload(self) -> dict:
        return {
            "family": WidthSiteFamily.ASSIGNMENT,
            "loc": [self.position.path, self.position.line, self.position.column, self.position.offset],
            "origin": None if self.position.origin is None else list(self.position.origin),
            "expansion": None if self.position.expansion is None else list(self.position.expansion),
            "module": None if self.module is None else module_to_payload(self.module),
            "kind": str(self.kind),
            "lhs": None if self.lhs is None else shape_to_payload(self.lhs),
            "rhs": None if self.rhs is None else shape_to_payload(self.rhs),
            "has_explicit_signedness_cast": self.has_explicit_signedness_cast,
            "is_sign_neutral": self.is_sign_neutral,
            "lhs_is_concatenation": self.lhs_is_concatenation,
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "AssignmentWidthSite":
        """Rebuild a site from `to_payload` data. Raises ValueError for another family or a malformed payload."""
        try:
            if WidthSiteFamily(payload["family"]) is not WidthSiteFamily.ASSIGNMENT:
                raise ValueError("not an assignment site")
            path, line, column, offset = payload["loc"]
            origin, module = payload["origin"], payload["module"]
            expansion = payload.get("expansion")
            lhs, rhs = payload["lhs"], payload["rhs"]
            return cls(
                SourcePosition(
                    str(path),
                    int(line),
                    int(column),
                    int(offset),
                    None if origin is None else (str(origin[0]), int(origin[1]), int(origin[2]), int(origin[3])),
                    None if expansion is None else (str(expansion[0]), str(expansion[1]), int(expansion[2]), int(expansion[3])),
                ),
                None if module is None else module_from_payload(module),
                AssignmentKind(payload["kind"]),
                None if lhs is None else shape_from_payload(lhs),
                None if rhs is None else shape_from_payload(rhs),
                bool(payload["has_explicit_signedness_cast"]),
                bool(payload["is_sign_neutral"]),
                bool(payload.get("lhs_is_concatenation", False)),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"assignment width site payload is malformed: {error}") from error


def module_to_payload(module: ModuleKey) -> dict:
    key = module.key
    return {
        "name": module.name,
        "path": key.path,
        "span": [key.start, key.end],
        "call_site": None if key.call_site is None else list(key.call_site),
    }


def module_from_payload(payload: dict) -> ModuleKey:
    start, end = payload["span"]
    call_site = payload["call_site"]
    key = SourceKey(
        str(payload["path"]),
        int(start),
        int(end),
        None if call_site is None else (str(call_site[0]), int(call_site[1])),
    )
    return ModuleKey(str(payload["name"]), key)


def _left_shape(record: AssignmentRecord, manager: object) -> ExprShape | None:
    if record.kind is AssignmentKind.INITIALIZER:
        return leaf_for_range(record.node.name.range, True, manager)
    view = assignment_view(record.node)
    return None if view is None else build_shape(view.left, manager)


def assignment_width_site(
    record: AssignmentRecord, manager: object, module: ModuleKey | None = None
) -> AssignmentWidthSite | None:
    """The site of `record`, or None when the construct has no position (it was not written in a file)."""
    if record.rhs is None:
        return None
    if kind_of(record.node) in SHIFT_ASSIGNMENT_KINDS:
        return None  # the amount of a shift is self-determined: nothing transfers from it to the target
    position = source_position(manager, record.node.sourceRange, assignment_anchor(record.node))
    if position is None:
        return None
    return AssignmentWidthSite(
        position=position,
        module=module,
        kind=record.kind,
        lhs=_left_shape(record, manager),
        rhs=build_shape(record.rhs, manager),
        has_explicit_signedness_cast=has_explicit_signedness_cast(record.rhs),
        is_sign_neutral=is_sign_neutral_expression(record.rhs),
        lhs_is_concatenation=len(record.targets) > 1,
    )

