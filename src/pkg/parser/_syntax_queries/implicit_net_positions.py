"""Whether an undeclared name at this position makes an implicit net, or is an error.

Under `default_nettype wire` the language declares an implicit net only where a name is used as a whole operand of a
connection: the left side of a continuous assignment (a whole name, or a name inside a concatenation), a port
connection of a module instance, or a terminal of a gate. A name used anywhere else (the right side of an assignment,
procedural code, an index, a select, the base of a path) is an undeclared name and the language rejects it. The
first use of the name decides, so the answer is read for that use from the syntax alone."""
from __future__ import annotations

from ..syntax_kinds import (
    CONTINUOUS_ASSIGN_KIND,
    ELEMENT_SELECT_EXPRESSION_KIND,
    ELEMENT_SELECT_KIND,
    IDENTIFIER_SELECT_NAME_KIND,
    MEMBER_ACCESS_EXPRESSION_KIND,
    NAMED_PORT_CONNECTION_KIND,
    ORDERED_PORT_CONNECTION_KIND,
    SCOPED_NAME_KIND,
    SIMPLE_ASSIGNMENT_KINDS,
)
from ..types import SyntaxNode
from ..traversal.visited_once import VisitedOnce

_PORT_CONNECTION_KINDS = {NAMED_PORT_CONNECTION_KIND, ORDERED_PORT_CONNECTION_KIND}
# a name under one of these is the base or the index of a select, or part of a path: not a whole operand
_NOT_A_WHOLE_OPERAND = {ELEMENT_SELECT_EXPRESSION_KIND, ELEMENT_SELECT_KIND, MEMBER_ACCESS_EXPRESSION_KIND, SCOPED_NAME_KIND}


def identifier_may_declare_implicit_net(raw: object) -> bool:
    """True when an undeclared name at this node becomes an implicit net under `default_nettype wire`."""
    if getattr(raw, "kind", None) == IDENTIFIER_SELECT_NAME_KIND:
        return False  # a name with a select (`x[0]`) is not a whole operand
    node = raw
    parent = getattr(node, "parent", None)
    seen = VisitedOnce()
    while isinstance(parent, SyntaxNode) and seen.first_time(parent):
        kind = getattr(parent, "kind", None)
        if kind in _NOT_A_WHOLE_OPERAND:
            return False
        if kind in _PORT_CONNECTION_KINDS:
            return True
        if kind in SIMPLE_ASSIGNMENT_KINDS:
            # only the left side of a continuous assignment declares the net
            return (
                getattr(parent, "left", None) is node
                and getattr(getattr(parent, "parent", None), "kind", None) == CONTINUOUS_ASSIGN_KIND
            )
        node, parent = parent, getattr(parent, "parent", None)
    return False
