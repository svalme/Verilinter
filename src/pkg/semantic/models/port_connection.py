from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from ...vocabulary.symbols.binding_style import POSITIONAL_STYLES, BindingStyle
from .fields_mapping import FieldsMapping


@dataclass
class PortConnection(FieldsMapping):
    """Represents a single port connection within a hierarchical module instantiation.

    Supports both strongly-typed attribute access (`conn.port_name`, `conn.kind`)
    and dictionary-style subscripting (`conn["port_name"]`, `conn.get("port_name")`)
    for seamless compatibility with existing rules and tests.
    """

    kind: BindingStyle
    location: dict[str, Any] | None = None
    port_name: str | None = None
    expr_text: str | None = None
    expr_name: str | None = None
    is_shorthand: bool = False
    # The connected expression's syntax node, kept while its file is walked so that the instance effect can find
    # the signals and the part of each one the connection names. Not stored, compared or shown.
    expr_node: Any = field(default=None, compare=False, repr=False)

    _FIELDS = (
        "kind",
        "location",
        "port_name",
        "expr_text",
        "expr_name",
        "is_shorthand",
    )

    @property
    def is_named(self) -> bool:
        return self.kind == BindingStyle.NAMED

    @property
    def is_positional(self) -> bool:
        """Written by position: an ordered expression or an empty slot of the port list."""
        return self.kind in POSITIONAL_STYLES

    @property
    def is_ordered(self) -> bool:
        return self.kind == BindingStyle.ORDERED

    @property
    def is_wildcard(self) -> bool:
        return self.kind == BindingStyle.WILDCARD

    @property
    def is_empty(self) -> bool:
        return self.kind == BindingStyle.EMPTY

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": str(self.kind),
            "location": dict(self.location) if self.location is not None else None,
            "port_name": self.port_name,
            "expr_text": self.expr_text,
            "expr_name": self.expr_name,
            "is_shorthand": self.is_shorthand,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | PortConnection) -> PortConnection:
        if isinstance(data, PortConnection):
            return data
        raw_loc = data.get("location")
        loc = dict(raw_loc) if raw_loc is not None else None
        return cls(
            kind=BindingStyle(data.get("kind", BindingStyle.EMPTY)),
            location=loc,
            port_name=data.get("port_name"),
            expr_text=data.get("expr_text"),
            expr_name=data.get("expr_name"),
            is_shorthand=bool(data.get("is_shorthand", False)),
        )
