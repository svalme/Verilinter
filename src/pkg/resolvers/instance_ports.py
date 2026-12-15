"""The parameter overrides an instance writes, by style (named or ordered)."""
from __future__ import annotations

from collections.abc import Mapping

from ..semantic.models import InstanceRecord, ParameterOverride
from ..vocabulary.symbols.binding_style import BindingStyle


def named_parameter_overrides(instantiation: InstanceRecord | dict[str, object]) -> list[ParameterOverride | dict[str, object]]:
    return [
        p
        for p in instantiation.get("parameter_overrides", [])
        if isinstance(p, (ParameterOverride, Mapping, dict)) and p.get("kind") == BindingStyle.NAMED
    ]


def ordered_parameter_overrides(
    instantiation: InstanceRecord | dict[str, object],
) -> list[ParameterOverride | dict[str, object]]:
    return [
        p
        for p in instantiation.get("parameter_overrides", [])
        if isinstance(p, (ParameterOverride, Mapping, dict)) and p.get("kind") == BindingStyle.ORDERED
    ]
