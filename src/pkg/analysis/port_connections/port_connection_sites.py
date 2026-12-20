"""The sites of port connections, recorded from one file's syntax for a later judgment.

A site keeps what is local to the file: where the connection is, which instance and port it names, and the shape of the
connected expression (`width_shapes.builder`). The widths come from the elaborated design when the site is judged, so no
width or signedness is read here. An instance that connects with `.*` has one site of its own, anchored at the instance, that
lists the ports written by name: the elaborated design says which ports the wildcard supplied. A connection with no
expression (`.p()`, a blank position) is not a site: `NO_UNCONNECTED_INSTANCE_PORTS` owns it.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...source_keys.keys import ModuleKey, SourcePosition
from ...source_keys.payloads import module_from_payload, module_to_payload, position_from_payload, position_to_payload
from ...vocabulary.symbols.binding_style import BindingStyle
from ..assignments.width_sites import WidthSiteFamily
from ..expressions.width_shapes.model import ExprShape, Leaf, shape_from_payload, shape_to_payload
from ..expressions.width_shapes.leaves import leaves_of

# The styles of a connection that has a site: a wildcard has one for the whole instance.
SITE_STYLES = frozenset({BindingStyle.NAMED, BindingStyle.ORDERED, BindingStyle.WILDCARD})


def _leaf_payload(leaf: Leaf) -> list:
    return [leaf.path, list(leaf.span), leaf.call_site and list(leaf.call_site)]


def _leaf_from_payload(payload: list) -> Leaf:
    path, span, call_site = payload
    return Leaf(str(path), (int(span[0]), int(span[1])), True, None if call_site is None else (str(call_site[0]), int(call_site[1])))


@dataclass(frozen=True)
class PortConnectionSite:
    """One connection of an instance, or the wildcard of an instance.

    `instance` is the name of the instance as written: the key under which the elaborated design stores its ports.
    A named or shorthand connection has `port_name`, an ordered one has `port_index` (blank positions count), and a wildcard
    has neither and lists the ports written by name in `explicit_ports` (an empty `.p()` is one of them).
    """

    position: SourcePosition
    module: ModuleKey | None
    instance: Leaf
    instance_name: str
    child_name: str | None
    style: BindingStyle
    port_name: str | None = None
    port_index: int | None = None
    is_shorthand: bool = False
    expr: ExprShape | None = None
    expr_text: str | None = None
    explicit_ports: tuple[str, ...] = ()
    has_explicit_signedness_cast: bool = False  # the expression is written with `$signed`, `$unsigned` or a signing cast
    is_sign_neutral: bool = False  # the expression's sign cannot differ from the port's (a comparison, a reduction)
    capacity_differs: bool = False  # the expression holds a signedness cast: `capacity_expr` is its shape without the casts
    capacity_expr: ExprShape | None = None  # None with `capacity_differs` set means that shape is unknown

    @property
    def capacity_shape(self) -> ExprShape | None:
        """The shape of the expression as arithmetic capacity reads it: a signedness cast around a product leaves the
        product's bits as they are."""
        return self.capacity_expr if self.capacity_differs else self.expr

    @property
    def order(self) -> tuple[str, int, tuple[str, int, int, int], int, str]:
        return (
            self.position.path,
            self.position.offset,
            self.position.origin or ("", 0, 0, 0),
            -1 if self.port_index is None else self.port_index,
            self.port_name or "",
        )

    def leaves(self) -> list[Leaf]:
        """The leaves of the connected expression and of its capacity shape. The instance leaf is not among them: it is looked up
        for the ports of the instance, not for a width, so Stage 2 asks for it by itself."""
        return leaves_of(self.expr) + leaves_of(self.capacity_expr)

    def to_payload(self) -> dict:
        return {
            "family": WidthSiteFamily.PORT_CONNECTION,
            **position_to_payload(self.position),
            "module": None if self.module is None else module_to_payload(self.module),
            "instance": _leaf_payload(self.instance),
            "instance_name": self.instance_name,
            "child_name": self.child_name,
            "style": str(self.style),
            "port_name": self.port_name,
            "port_index": self.port_index,
            "is_shorthand": self.is_shorthand,
            "expr": None if self.expr is None else shape_to_payload(self.expr),
            "expr_text": self.expr_text,
            "explicit_ports": list(self.explicit_ports),
            "has_explicit_signedness_cast": self.has_explicit_signedness_cast,
            "is_sign_neutral": self.is_sign_neutral,
            "capacity_differs": self.capacity_differs,
            "capacity_expr": None if self.capacity_expr is None else shape_to_payload(self.capacity_expr),
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "PortConnectionSite":
        """Raises ValueError for another family or a malformed payload."""
        try:
            if WidthSiteFamily(payload["family"]) is not WidthSiteFamily.PORT_CONNECTION:
                raise ValueError("not a port connection site")
            module = payload["module"]
            style = BindingStyle(payload["style"])
            if style not in SITE_STYLES:
                raise ValueError(f"a {style} connection has no site")
            index = payload["port_index"]
            expr = payload["expr"]
            capacity = payload.get("capacity_expr")
            return cls(
                position_from_payload(payload),
                None if module is None else module_from_payload(module),
                _leaf_from_payload(payload["instance"]),
                str(payload["instance_name"]),
                None if payload["child_name"] is None else str(payload["child_name"]),
                style,
                None if payload["port_name"] is None else str(payload["port_name"]),
                None if index is None else int(index),
                bool(payload["is_shorthand"]),
                None if expr is None else shape_from_payload(expr),
                None if payload["expr_text"] is None else str(payload["expr_text"]),
                tuple(str(name) for name in payload["explicit_ports"]),
                bool(payload["has_explicit_signedness_cast"]),
                bool(payload["is_sign_neutral"]),
                bool(payload.get("capacity_differs", False)),
                None if capacity is None else shape_from_payload(capacity),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"port connection site payload is malformed: {error}") from error
