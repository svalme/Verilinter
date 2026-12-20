"""The sites of the actual arguments of calls, recorded from one file's syntax for a later judgment.

A site keeps what is local to the file: where the argument is, which call and which formal it names (by position or by name),
and the shape of the argument expression (`width_shapes.builder`). The formal's width, signedness and direction come from the
elaborated design when the site is judged, so none of them is read here. `argument` is the leaf under which the elaborated
design stores the formal the compiler passed the expression to. An argument a call leaves out (`f(, x)`, `.a()`) is not a site:
the callee's default fills it. A call of a system function or task has no site.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...source_keys.keys import ModuleKey, SourcePosition
from ...source_keys.payloads import module_from_payload, module_to_payload, position_from_payload, position_to_payload
from ...vocabulary.symbols.binding_style import BindingStyle
from ..expressions.site_guards import SiteGuard, guards_from_payload, guards_to_payload
from ..assignments.width_sites import WidthSiteFamily
from ..expressions.width_shapes.model import ExprShape, Leaf, shape_from_payload, shape_to_payload
from ..expressions.width_shapes.leaves import leaves_of

# The styles of an argument that has a site: an empty position has none.
SITE_STYLES = frozenset({BindingStyle.NAMED, BindingStyle.ORDERED})


@dataclass(frozen=True)
class CallArgumentSite:
    """One actual argument of a call.

    An ordered argument has `argument_index` (empty positions count), a named one has `formal_name`. `callee` is the name as
    written (`f`, `pk::f`). `expr` is the shape of the argument expression, None when part of it is unknown.
    """

    position: SourcePosition
    module: ModuleKey | None
    argument: Leaf
    callee: str
    style: BindingStyle
    formal_name: str | None = None
    argument_index: int | None = None
    expr: ExprShape | None = None
    expr_text: str | None = None
    has_explicit_signedness_cast: bool = False  # the expression is written with `$signed`, `$unsigned` or a signing cast
    is_sign_neutral: bool = False  # the expression's sign cannot change what it means (an unsized decimal literal)
    capacity_differs: bool = False  # the expression holds a signedness cast: `capacity_expr` is its shape without the casts
    capacity_expr: ExprShape | None = None  # None with `capacity_differs` set means that shape is unknown
    is_concatenation: bool = False  # the argument is a concatenation, which takes no declared signedness, so an output has none to compare
    guards: tuple[SiteGuard, ...] = ()  # the `if` and `?:` conditions above the call, innermost first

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
            -1 if self.argument_index is None else self.argument_index,
            self.formal_name or "",
        )

    def leaves(self) -> list[Leaf]:
        """The leaves of the argument expression and of its capacity shape. `argument` is not among them: it is looked up for
        the formal of the call, not for a width, so Stage 2 asks for it by itself. The conditions of the guards are looked up for
        their value."""
        return leaves_of(self.expr) + leaves_of(self.capacity_expr) + [guard.condition for guard in self.guards]

    def to_payload(self) -> dict:
        return {
            "family": WidthSiteFamily.CALL_ARGUMENT,
            **position_to_payload(self.position),
            "module": None if self.module is None else module_to_payload(self.module),
            "argument": shape_to_payload(self.argument),
            "callee": self.callee,
            "style": str(self.style),
            "formal_name": self.formal_name,
            "argument_index": self.argument_index,
            "expr": None if self.expr is None else shape_to_payload(self.expr),
            "expr_text": self.expr_text,
            "has_explicit_signedness_cast": self.has_explicit_signedness_cast,
            "is_sign_neutral": self.is_sign_neutral,
            "capacity_differs": self.capacity_differs,
            "capacity_expr": None if self.capacity_expr is None else shape_to_payload(self.capacity_expr),
            "is_concatenation": self.is_concatenation,
            "guards": guards_to_payload(self.guards),
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "CallArgumentSite":
        """Raises ValueError for another family or a malformed payload."""
        try:
            if WidthSiteFamily(payload["family"]) is not WidthSiteFamily.CALL_ARGUMENT:
                raise ValueError("not a call argument site")
            module = payload["module"]
            style = BindingStyle(payload["style"])
            if style not in SITE_STYLES:
                raise ValueError(f"a {style} argument has no site")
            argument = shape_from_payload(payload["argument"])
            if not isinstance(argument, Leaf):
                raise ValueError("the argument is not a leaf")
            index = payload["argument_index"]
            expr = payload["expr"]
            capacity = payload.get("capacity_expr")
            return cls(
                position_from_payload(payload),
                None if module is None else module_from_payload(module),
                argument,
                str(payload["callee"]),
                style,
                None if payload["formal_name"] is None else str(payload["formal_name"]),
                None if index is None else int(index),
                None if expr is None else shape_from_payload(expr),
                None if payload["expr_text"] is None else str(payload["expr_text"]),
                bool(payload["has_explicit_signedness_cast"]),
                bool(payload["is_sign_neutral"]),
                bool(payload.get("capacity_differs", False)),
                None if capacity is None else shape_from_payload(capacity),
                bool(payload.get("is_concatenation", False)),
                guards_from_payload(payload.get("guards", [])),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"call argument site payload is malformed: {error}") from error
