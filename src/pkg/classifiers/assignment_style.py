"""The style of a procedural assignment: blocking or non-blocking."""
from __future__ import annotations

from enum import StrEnum

from .classification import Classification
from ..semantic.models import AssignmentKind
from ..parser.syntax_kinds import CONTINUOUS_ASSIGN_KIND
from ..parser._syntax_queries.assignment_records import assignment_kind_of
from ..parser.syntax import is_loop_control_assignment


class AssignmentStyle(StrEnum):
    """The style a procedural assignment states. The values are the words the language uses."""

    BLOCKING = "blocking"
    NONBLOCKING = "nonblocking"


def classify_assignment_style(raw: object) -> Classification[AssignmentStyle]:
    """The style a procedural assignment states: `AssignmentStyle.BLOCKING` or `AssignmentStyle.NONBLOCKING`, else silent.

    The operator states the style (`=` and a compound `+=` are blocking, `<=` is non-blocking). An assignment
    in the header of a `for` loop or a loop generate counts iterations, and the loop body writes the data, so
    it states no style; a continuous `assign` states none either. A node that is not an assignment is silent."""
    kind = assignment_kind_of(raw)
    if kind is None or is_loop_control_assignment(raw):
        return Classification.silent()
    if getattr(getattr(raw, "parent", None), "kind", None) == CONTINUOUS_ASSIGN_KIND:
        return Classification.silent()
    return Classification.stated(AssignmentStyle.NONBLOCKING if kind is AssignmentKind.NONBLOCKING else AssignmentStyle.BLOCKING)
