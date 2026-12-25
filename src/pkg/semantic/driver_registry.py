"""Driver and control-flow registry: driver kinds, checked always blocks, and branch constructs."""
from __future__ import annotations

from .driver_id import DriverId
from .driver_kind import DriverKind


class DriverRegistry:
    """Stores driver classifications and branching-construct metadata collected during a file walk."""

    def __init__(self) -> None:
        self.driver_kinds: dict[DriverId, DriverKind] = {}
        self.checked_always_drivers: set[DriverId] = set()
        self.branch_constructs: dict[str, tuple[set[int] | None, tuple[tuple[str, int], ...]]] = {}

    def record_driver_kind(self, driver_id: DriverId, kind: DriverKind) -> None:
        """Record what owns the writes of `driver_id`: a continuous assign or a kind of procedural block."""
        self.driver_kinds[driver_id] = kind

    def record_checked_always_driver(self, driver_id: DriverId) -> None:
        """Record that `driver_id` is an `always_comb`, `always_ff` or `always_latch` block."""
        self.checked_always_drivers.add(driver_id)

    def is_checked_always_driver(self, driver_id: DriverId | None) -> bool:
        return driver_id is not None and driver_id in self.checked_always_drivers

    def driver_kind(self, driver_id: DriverId | None) -> DriverKind | None:
        """What owns the writes of `driver_id`, or None for an id that is not a continuous assign or a
        procedural block (an instance port, a clocking block) or that was never recorded."""
        return None if driver_id is None else self.driver_kinds.get(driver_id)

    def register_branch_construct(
        self,
        construct_id: str,
        required_branches: set[int] | None,
        parent_signature: tuple[tuple[str, int], ...] = (),
    ) -> None:
        """Record branching construct metadata (required branches for exhaustiveness,
        and enclosing parent branch signature) for control-flow analysis."""
        self.branch_constructs[construct_id] = (required_branches, parent_signature)
