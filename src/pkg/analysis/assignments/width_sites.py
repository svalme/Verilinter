"""The width-check sites of assignments, recorded from one file's syntax for a later width judgment.

A site keeps what is local to the file: where the assignment is, the shape of each side (`width_shapes.builder`) and the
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

from ...source_keys.keys import ModuleKey, SourcePosition, assignment_anchor, source_position
from ...source_keys.payloads import module_from_payload, module_to_payload, position_from_payload, position_to_payload
from ...parser.syntax import has_explicit_signedness_cast, is_sign_neutral_expression
from ...parser.syntax_kinds import ADD_ASSIGNMENT_KIND, SHIFT_ASSIGNMENT_KINDS, SUBTRACT_ASSIGNMENT_KIND
from ...parser.node_access import kind_of
from ...semantic.models.assignment_record import AssignmentKind, AssignmentRecord
from ...vocabulary.symbols.symbol_kind import SymbolKind
from ..expressions.site_guards import SiteGuard, guards_from_payload, guards_to_payload
from ..expressions.width_shapes.builder import build_shape, build_shape_with_capacity, leaf_for_range
from ..expressions.width_shapes.leaves import condition_leaves_of, leaves_of
from ..expressions.width_shapes.model import BinaryShapeOp, ExprShape, Leaf, shape_from_payload, shape_to_payload
from .assignment_records import assignment_view


class WidthSiteFamily(StrEnum):
    ASSIGNMENT = "assignment"
    COMPARISON = "comparison"
    SHIFT = "shift"
    INDEX = "index"
    SELECT = "select"
    PART_SELECT_WIDTH = "part_select_width"
    DIV_MOD = "div_mod"
    CASE_ITEMS = "case_items"
    PORT_CONNECTION = "port_connection"
    CALL_ARGUMENT = "call_argument"
    CASE_GENERATE_ITEMS = "case_generate_items"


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
    capacity_differs: bool = False  # the right side holds a signedness cast: `capacity_rhs` is its shape without the casts
    capacity_rhs: ExprShape | None = None  # None with `capacity_differs` set means that shape is unknown
    guards: tuple[SiteGuard, ...] = ()  # the `if` and `?:` conditions above the assignment, innermost first
    compound_op: BinaryShapeOp | None = None  # `+=` or `-=`: the operator `x op= y` applies to the target and the right side
    target_is_genvar: bool = False  # every written reference is a genvar: an elaboration-time value, which cannot wrap

    @property
    def capacity_shape(self) -> ExprShape | None:
        """The shape of the right side as arithmetic capacity reads it: a signedness cast around a product leaves the
        product's bits as they are."""
        return self.capacity_rhs if self.capacity_differs else self.rhs

    @property
    def order(self) -> tuple[str, int, tuple[str, int, int, int], str]:
        """Where the site sorts among the sites of one file, so their order does not depend on the walk."""
        return (self.position.path, self.position.offset, self.position.origin or ("", 0, 0, 0), str(self.kind))

    def leaves(self) -> list[Leaf]:
        """Every leaf the judgment of the site looks up: the leaves of both sides, the conditions of the conditionals in them and
        the conditions the assignment sits under. Stage 2 asks the compiler for each of them and places the site by them."""
        leaves = [leaf for shape in (self.lhs, self.rhs, self.capacity_rhs) for leaf in leaves_of(shape)]
        leaves += [leaf for shape in (self.lhs, self.rhs, self.capacity_rhs) for leaf in condition_leaves_of(shape)]
        return leaves + [guard.condition for guard in self.guards]

    def to_payload(self) -> dict:
        return {
            "family": WidthSiteFamily.ASSIGNMENT,
            **position_to_payload(self.position),
            "module": None if self.module is None else module_to_payload(self.module),
            "kind": str(self.kind),
            "lhs": None if self.lhs is None else shape_to_payload(self.lhs),
            "rhs": None if self.rhs is None else shape_to_payload(self.rhs),
            "has_explicit_signedness_cast": self.has_explicit_signedness_cast,
            "is_sign_neutral": self.is_sign_neutral,
            "lhs_is_concatenation": self.lhs_is_concatenation,
            "capacity_differs": self.capacity_differs,
            "capacity_rhs": None if self.capacity_rhs is None else shape_to_payload(self.capacity_rhs),
            "guards": guards_to_payload(self.guards),
            "compound_op": None if self.compound_op is None else str(self.compound_op),
            "target_is_genvar": self.target_is_genvar,
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "AssignmentWidthSite":
        """Rebuild a site from `to_payload` data. Raises ValueError for another family or a malformed payload."""
        try:
            if WidthSiteFamily(payload["family"]) is not WidthSiteFamily.ASSIGNMENT:
                raise ValueError("not an assignment site")
            module = payload["module"]
            lhs, rhs = payload["lhs"], payload["rhs"]
            capacity = payload.get("capacity_rhs")
            compound_op = payload.get("compound_op")
            return cls(
                position_from_payload(payload),
                None if module is None else module_from_payload(module),
                AssignmentKind(payload["kind"]),
                None if lhs is None else shape_from_payload(lhs),
                None if rhs is None else shape_from_payload(rhs),
                bool(payload["has_explicit_signedness_cast"]),
                bool(payload["is_sign_neutral"]),
                bool(payload.get("lhs_is_concatenation", False)),
                bool(payload.get("capacity_differs", False)),
                None if capacity is None else shape_from_payload(capacity),
                guards_from_payload(payload.get("guards", [])),
                None if compound_op is None else BinaryShapeOp(compound_op),
                bool(payload.get("target_is_genvar", False)),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"assignment width site payload is malformed: {error}") from error


_COMPOUND_OPS = {ADD_ASSIGNMENT_KIND: BinaryShapeOp.ADD, SUBTRACT_ASSIGNMENT_KIND: BinaryShapeOp.SUB}


def _left_shape(record: AssignmentRecord, manager: object) -> ExprShape | None:
    if record.kind is AssignmentKind.INITIALIZER:
        return leaf_for_range(record.node.name.range, True, manager)
    view = assignment_view(record.node)
    return None if view is None else build_shape(view.left, manager)


def assignment_width_site(
    record: AssignmentRecord, manager: object, module: ModuleKey | None = None, guards: tuple[SiteGuard, ...] = ()
) -> AssignmentWidthSite | None:
    """The site of `record`, or None when the construct has no position (it was not written in a file)."""
    if record.rhs is None:
        return None
    if kind_of(record.node) in SHIFT_ASSIGNMENT_KINDS:
        return None  # the amount of a shift is self-determined: nothing transfers from it to the target
    position = source_position(manager, record.node.sourceRange, assignment_anchor(record.node))
    if position is None:
        return None
    rhs, capacity_rhs, capacity_differs = build_shape_with_capacity(record.rhs, manager)
    return AssignmentWidthSite(
        position=position,
        module=module,
        kind=record.kind,
        lhs=_left_shape(record, manager),
        rhs=rhs,
        has_explicit_signedness_cast=has_explicit_signedness_cast(record.rhs),
        is_sign_neutral=is_sign_neutral_expression(record.rhs),
        lhs_is_concatenation=len(record.targets) > 1,
        capacity_differs=capacity_differs,
        capacity_rhs=capacity_rhs,
        guards=guards,
        compound_op=_COMPOUND_OPS.get(kind_of(record.node)) if record.kind is AssignmentKind.COMPOUND else None,
        target_is_genvar=bool(record.targets)
        and all(target.base_symbol is not None and target.base_symbol.kind is SymbolKind.GENVAR for target in record.targets),
    )

