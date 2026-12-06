"""Instantiation hierarchy registry: module references, instantiation edges, instances, and width/recursion hooks."""
from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

from .models.instance_record import InstanceRecord

if TYPE_CHECKING:
    from ..vocabulary.findings.location import Location


class HierarchyRegistry:
    """Stores module instantiation relationships and cross-file connection metadata."""

    def __init__(self) -> None:
        self.module_references: list[tuple[str, Location]] = []
        self.instantiation_edges: list[tuple[str, str, Location]] = []  # (from_module, to_module, location)
        self.instantiations: list[InstanceRecord] = []
        # asks slang whether an instantiation cycle (module names) recurses without end; None when no sources are at hand
        self.recursion_check: Callable[[Sequence[str]], bool] | None = None
        # True when the whole-set width record was left out because no enabled rule declares `needs_connection_widths`;
        # a read of the elaborated widths of a connection then stops the analysis (`UndeclaredRecordRead`).
        self.connection_widths_skipped: bool = False

    def register_module_reference(self, name: str, location: Location) -> None:
        """Record an instantiation site referencing a module type by name."""
        self.module_references.append((name, location))

    def register_instantiation_edge(self, from_module: str, to_module: str, location: Location) -> None:
        """Record that `from_module` instantiates `to_module` at `location`, for hierarchy-cycle detection."""
        self.instantiation_edges.append((from_module, to_module, location))

    def register_instantiation(self, record: InstanceRecord | dict[str, object]) -> None:
        inst = record if isinstance(record, InstanceRecord) else InstanceRecord.from_dict(record)
        self.instantiations.append(inst)
