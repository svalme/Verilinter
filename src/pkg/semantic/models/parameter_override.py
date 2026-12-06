from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from ...vocabulary.symbols.binding_style import BindingStyle
from .fields_mapping import FieldsMapping


@dataclass
class ParameterOverride(FieldsMapping):
    """Represents a parameter override (named or ordered) on an instantiation.

    Supports both strongly-typed attribute access (`override.param_name`, `override.kind`)
    and dictionary-style subscripting (`override["param_name"]`, `override.get("param_name")`)
    for seamless compatibility.
    """

    kind: BindingStyle
    location: dict[str, Any] | None = None
    param_name: str | None = None
    expr_text: str | None = None
    expr_value: int | None = None

    _FIELDS = ("kind", "location", "param_name", "expr_text", "expr_value")

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": str(self.kind),
            "location": dict(self.location) if self.location is not None else None,
            "param_name": self.param_name,
            "expr_text": self.expr_text,
            "expr_value": self.expr_value,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | ParameterOverride) -> ParameterOverride:
        if isinstance(data, ParameterOverride):
            return data
        raw_loc = data.get("location")
        loc = dict(raw_loc) if raw_loc is not None else None
        return cls(
            kind=BindingStyle(data.get("kind", BindingStyle.ORDERED)),
            location=loc,
            param_name=data.get("param_name"),
            expr_text=data.get("expr_text"),
            expr_value=data.get("expr_value") if isinstance(data.get("expr_value"), int) else None,
        )
