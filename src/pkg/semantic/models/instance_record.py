from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from ...source_keys.generate_arm import GenerateArm, arm_from_payload, arm_payload
from ...vocabulary.symbols.binding_style import InstanceConnectionStyle, InstanceOverrideStyle
from .fields_mapping import FieldsMapping
from .parameter_override import ParameterOverride
from .port_connection import PortConnection


def _as_tuples(item: Any) -> Any:
    """`item` with every list inside it, at any depth, replaced by a tuple (the store gives lists back for tuples).

    The nesting is walked with a list of pending sequences, not by calls, so its depth costs memory and not call stack. A
    sequence that holds itself (built by hand, never read from the store) is answered with an empty tuple where it repeats.
    The path is checked by identity against the pending sequences, which costs the depth of the nesting for each part: the
    stored signatures are two or three levels deep."""
    if not isinstance(item, (list, tuple)):
        return item
    pending: list[tuple[Any, Iterator[Any], list[Any]]] = [(item, iter(item), [])]  # (sequence, its parts still to read, parts converted)
    while True:
        _sequence, remaining, converted = pending[-1]
        for part in remaining:
            if not isinstance(part, (list, tuple)):
                converted.append(part)
            elif any(part is open_sequence for open_sequence, _remaining, _converted in pending):
                converted.append(())
            else:
                pending.append((part, iter(part), []))
                break
        else:
            pending.pop()
            result = tuple(converted)
            if not pending:
                return result
            pending[-1][2].append(result)


@dataclass
class InstanceRecord(FieldsMapping):
    """Represents a hierarchical module instance record registered during AST walk.

    Maintains connections, parameter overrides, location, and branch exclusivity
    metadata. Supports both strongly-typed attribute access and dictionary-style
    subscripting for backward compatibility.
    """

    parent_module: str | None = None
    child_module: str | None = None
    instance_name: str | None = None
    location: dict[str, Any] | None = None
    connection_style: InstanceConnectionStyle = InstanceConnectionStyle.EMPTY
    connections: list[PortConnection] = field(default_factory=list)
    parameter_override_style: InstanceOverrideStyle = InstanceOverrideStyle.NONE
    parameter_overrides: list[ParameterOverride] = field(default_factory=list)
    generate_branch_signature: tuple[Any, ...] = ()
    # True when the instance sits in a generate branch that the default parameter values switch off.
    in_inactive_generate_branch: bool = False
    # The arm of each generate loop, `if` and `case` the instance sits in, loops first, innermost first (`analysis/generate/arms.py`).
    # It depends on the file's text only, so it is kept with the file's result. None marks an arm whose construct has no key. Empty for
    # an instance outside every generate construct, and for one that was walked from text and not from a file.
    generate_arms: tuple[GenerateArm | None, ...] = ()
    # Derived once every file is merged (`resolve_connections`): one ConnectionRecord per port. Not a stored
    # field, so it is not serialised, compared or printed.
    connection_records: list[Any] = field(default_factory=list, compare=False, repr=False)
    # The scope the instantiation sits in, kept while its file is walked so that the signals it connects
    # are found where they are declared (a generate block's own wire, not a module-level one of the same
    # name). Not stored, compared or printed, and cleared before a worker returns.
    scope: Any = field(default=None, compare=False, repr=False)

    _FIELDS = (
        "parent_module",
        "child_module",
        "instance_name",
        "location",
        "connection_style",
        "connections",
        "parameter_override_style",
        "parameter_overrides",
        "generate_branch_signature",
        "in_inactive_generate_branch",
        "generate_arms",
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "parent_module": self.parent_module,
            "child_module": self.child_module,
            "instance_name": self.instance_name,
            "location": dict(self.location) if self.location is not None else None,
            "connection_style": str(self.connection_style),
            "connections": [c.to_dict() for c in self.connections],
            "parameter_override_style": str(self.parameter_override_style),
            "parameter_overrides": [p.to_dict() for p in self.parameter_overrides],
            "generate_branch_signature": self.generate_branch_signature,
            "in_inactive_generate_branch": self.in_inactive_generate_branch,
            "generate_arms": [arm_payload(arm) for arm in self.generate_arms],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | InstanceRecord) -> InstanceRecord:
        if isinstance(data, InstanceRecord):
            return data

        raw_conns = data.get("connections", [])
        connections = [
            c if isinstance(c, PortConnection) else PortConnection.from_dict(c)
            for c in (raw_conns if isinstance(raw_conns, Sequence) else [])
        ]

        raw_overrides = data.get("parameter_overrides", [])
        overrides = [
            p if isinstance(p, ParameterOverride) else ParameterOverride.from_dict(p)
            for p in (raw_overrides if isinstance(raw_overrides, Sequence) else [])
        ]

        raw_sig = data.get("generate_branch_signature", ())
        if isinstance(raw_sig, (list, tuple)):
            sig = _as_tuples(raw_sig)
        else:
            sig = ()

        raw_loc = data.get("location")
        loc = dict(raw_loc) if raw_loc is not None else None

        return cls(
            parent_module=data.get("parent_module"),
            child_module=data.get("child_module"),
            instance_name=data.get("instance_name"),
            location=loc,
            connection_style=InstanceConnectionStyle(data.get("connection_style", InstanceConnectionStyle.EMPTY)),
            connections=connections,
            parameter_override_style=InstanceOverrideStyle(data.get("parameter_override_style", InstanceOverrideStyle.NONE)),
            parameter_overrides=overrides,
            generate_branch_signature=sig,
            in_inactive_generate_branch=bool(data.get("in_inactive_generate_branch", False)),
            generate_arms=tuple(arm_from_payload(parts) for parts in data.get("generate_arms", ())),
        )
