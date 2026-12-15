"""Judges one port connection against the facts of one elaborated instance.

A site (`port_connection_sites.PortConnectionSite`) keeps the shape of the connected expression. This module takes the facts
of the port (its width, sign and direction in the instance) and the facts of the leaves of the expression, and says whether the
widths differ, the signs differ, or one of them is not known. It reads no syntax tree and no scope, and falls back on no
estimate and no declared default.

An explicit or positional connection is an assignment between the two sides: the connected expression is sized at the port's
width when it can grow with its context, and each element of an instance array takes a slice, so the connection is as wide as
the port times the number of instances, or as wide as the port, which every element then shares. A `.name` or `.*` connection has no expression written: its operand is the signal the
compiler bound, read as the width and sign it has (`PortOperand`). `ref` and `inout` connections are not judged for width.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from ...semantic.expr_type import ExprType, WidthDetermination
from ...vocabulary.symbols.binding_style import BindingStyle
from ...vocabulary.symbols.port_direction import PortDirection
from ..assignments.width_judgment import LeafFacts, capacity_verdict, constant_of, grows_with_context, shape_width
from ..expressions.width_shape_constants import is_non_negative_constant
from ..expressions.width_shape_evaluation import ShapeWidth
from .port_connection_sites import PortConnectionSite


class PortUnknown(StrEnum):
    """Which side's width the instance does not give."""

    PORT_WIDTH = "port_width"
    CONNECTION_WIDTH = "connection_width"


@dataclass(frozen=True)
class PortFacts:
    """The port as one instance has it. `width` is None when the instance has no integral width for it."""

    direction: PortDirection | None
    width: int | None
    signed: bool | None
    is_type_parameter: bool
    is_interface: bool
    uses_default: bool
    array_size: int = 1
    four_state: bool | None = None  # whether the port can hold x and z; None when it has no integral type
    operand_four_state: bool | None = None  # the same for the signal a `.name` or `.*` connection joins; None when not recorded
    is_integral: bool = True  # False for an unpacked array, a real or a string: no bit width to compare, which is not an unknown width


@dataclass(frozen=True)
class PortOperand:
    """What the compiler bound to a port that no expression was written for (`.name`, `.*`)."""

    width: int | None
    signed: bool | None
    constant: int | None = None


@dataclass(frozen=True)
class TypeDifference:
    """How a `.name` or `.*` connection differs from its port in the three things that make two vector types equivalent.
    Each is `(port, connection)` where they differ and None where they agree or the connection's fact is not known."""

    width: tuple[int, int] | None = None
    signed: tuple[bool, bool] | None = None
    four_state: tuple[bool, bool] | None = None

    @property
    def differs(self) -> bool:
        return self.width is not None or self.signed is not None or self.four_state is not None


@dataclass(frozen=True)
class PortJudgment:
    """The verdict of one connection in one instance.

    `width` is `(port width, connection width)`, the port width counting every element of an instance array.
    `signedness` is `(port signed, connection signed)`. `unknown` says which width is missing. `capacity` is set when an
    arithmetic expression read into an input can fill more bits than the port holds. `type_difference` is set for a `.name` or
    `.*` connection that joins a type of another width, sign or 2-state or 4-state kind. All five None: the
    connection is fine in this instance, or it is one the rules do not judge (an interface, a default, a `ref`).
    """

    width: tuple[int, int] | None = None
    signedness: tuple[bool, bool] | None = None
    unknown: PortUnknown | None = None
    capacity: tuple[int, int] | None = None  # (port width, arithmetic capacity of the connection) when the capacity exceeds both
    type_difference: TypeDifference | None = None  # set for a `.name` or `.*` connection whose type is not equivalent to its port's


def is_equivalence_style(site: PortConnectionSite) -> bool:
    """True for a `.name`, `.name` shorthand or `.*` connection, which the language requires to join equivalent types."""
    return site.style is BindingStyle.WILDCARD or site.is_shorthand


def judge_port_connection(
    site: PortConnectionSite, port: PortFacts, facts: LeafFacts, operand: PortOperand | None = None
) -> PortJudgment | None:
    """The verdict of `site` for `port` in the instance behind `facts`, or None when nothing is judged there."""
    if port.is_interface or port.uses_default or port.direction is None or not port.is_integral:
        return None
    if site.style is BindingStyle.WILDCARD:
        if operand is None:
            return None
        value = ShapeWidth(operand.width, bool(operand.signed))
        constant = operand.constant
    elif site.expr is None:
        return None
    else:
        value = shape_width(site.expr, facts)
        constant = None
    port_width = None if port.width is None else port.width * port.array_size
    unknown = _unknown(port, port_width, value)
    if unknown is not None:
        return PortJudgment(unknown=unknown)
    if value is None or port.signed is None:
        return None
    return PortJudgment(
        _width_verdict(site, port, port_width, value),
        _signedness_verdict(site, port, value, constant, facts),
        capacity=_capacity_of_connection(site, port, port_width, value, facts),
        type_difference=_type_difference(site, port, value),
    )


def _type_difference(site: PortConnectionSite, port: PortFacts, value: ShapeWidth) -> TypeDifference | None:
    """The difference between the signal a `.name` or `.*` connection joins and the port, for every direction: the language
    requires the two types to be equivalent, whatever the direction. An instance array is not judged, because it is the
    elements together or one element that the signal is joined to."""
    if not is_equivalence_style(site) or port.array_size > 1 or port.width is None or value.width is None:
        return None
    width = (port.width, value.width) if port.width != value.width else None
    signed = None if port.signed is None or port.signed == value.signed else (port.signed, value.signed)
    state = None
    if port.four_state is not None and port.operand_four_state is not None and port.four_state != port.operand_four_state:
        state = (port.four_state, port.operand_four_state)
    difference = TypeDifference(width, signed, state)
    return difference if difference.differs else None


def _capacity_of_connection(
    site: PortConnectionSite, port: PortFacts, port_width: int | None, value: ShapeWidth, facts: LeafFacts
) -> tuple[int, int] | None:
    """The arithmetic capacity of an expression read into an input port: the connection is sized at the port, so the width
    rules see no loss, but a sum or a product can fill more bits than the port holds. Only an explicit or positional connection
    to an input of one element has an expression sized by the port."""
    if port_width is None or port.direction is not PortDirection.INPUT or port.array_size > 1 or is_equivalence_style(site):
        return None
    return capacity_verdict(site.capacity_shape, port_width, value.lower_bound, facts)


def _unknown(port: PortFacts, port_width: int | None, value: ShapeWidth | None) -> PortUnknown | None:
    """An unsized literal has no width and needs none: it fills the port. A port typed by a type parameter has the width of the
    type its instance passes, so a port with no width there is the exemption the unknown-width report has always had."""
    if port_width is None:
        return None if port.is_type_parameter else PortUnknown.PORT_WIDTH
    return PortUnknown.CONNECTION_WIDTH if value is None else None


def _width_verdict(site: PortConnectionSite, port: PortFacts, port_width: int | None, value: ShapeWidth) -> tuple[int, int] | None:
    if port_width is None or port.direction in (PortDirection.REF, PortDirection.INOUT):
        return None
    if value.width is None:
        # no width, but a known floor (a conditional with an unsized arm) still loses the bits past the port
        floor = ExprType(lower_bound=value.lower_bound)
        return (port_width, value.lower_bound) if floor.exceeds(port_width) else None
    # only a value read into an input is sized by its context; an output is the target of the port's value
    grows = port.direction is PortDirection.INPUT and site.expr is not None and grows_with_context(site.expr)
    if port.array_size > 1 and value.width == port.width:
        return None  # a connection as wide as one element is the same signal for every element of an instance array
    if ExprType(value.width, value.signed, WidthDetermination.of(grows)).differs_from(port_width):
        return (port_width, value.width)
    return None


def _signedness_verdict(
    site: PortConnectionSite, port: PortFacts, value: ShapeWidth, constant: int | None, facts: LeafFacts
) -> tuple[bool, bool] | None:
    if site.has_explicit_signedness_cast or site.is_sign_neutral or port.signed == value.signed:
        return None
    if value.signed and not port.signed:
        if constant is not None and constant >= 0:
            return None  # a non-negative constant reads the same in an unsigned port
        if site.expr is not None and is_non_negative_constant(site.expr, constant_of(facts)):
            return None
    return (bool(port.signed), value.signed)
