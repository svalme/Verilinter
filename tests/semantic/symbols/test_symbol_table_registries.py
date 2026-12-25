"""Unit tests for SymbolTable's composed sub-registries: HierarchyRegistry, DriverRegistry, and WalkMetadata."""
from __future__ import annotations

from src.pkg.semantic.driver_id import BlockDriverId
import pytest

from src.pkg.semantic.driver_kind import DriverKind
from src.pkg.semantic.driver_registry import DriverRegistry
from src.pkg.semantic.hierarchy_registry import HierarchyRegistry
from src.pkg.semantic.models.instance_record import InstanceRecord
from src.pkg.semantic.models.reset_style import ResetStyle
from src.pkg.semantic.models.reset_style_event import ResetStyleEvent
from src.pkg.semantic.resolution import ResolutionStatus, UnresolvedReference
from src.pkg.semantic.scope import Scope
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.semantic.walk_metadata import WalkMetadata


def test_hierarchy_registry_tracks_references_edges_and_instances() -> None:
    registry = HierarchyRegistry()
    loc = {"file": "top.sv", "line": 4, "col": 3}
    registry.register_module_reference("child", loc)
    registry.register_instantiation_edge("top", "child", loc)
    registry.register_instantiation(
        {"parent_module": "top", "child_module": "child", "instance_name": "u_c", "location": loc}
    )

    assert registry.module_references == [("child", loc)]
    assert registry.instantiation_edges == [("top", "child", loc)]
    assert len(registry.instantiations) == 1
    assert isinstance(registry.instantiations[0], InstanceRecord)
    assert registry.instantiations[0].instance_name == "u_c"


def test_driver_registry_tracks_kinds_checked_always_and_branch_constructs() -> None:
    registry = DriverRegistry()
    registry.record_driver_kind(BlockDriverId("drv", "", 1, 1), DriverKind.SEQUENTIAL)
    registry.record_checked_always_driver(BlockDriverId("drv", "", 1, 1))
    registry.register_branch_construct("if:1", {0, 1}, (("top", 0),))

    assert registry.driver_kind(BlockDriverId("drv", "", 1, 1)) is DriverKind.SEQUENTIAL
    assert registry.driver_kind(None) is None
    assert registry.is_checked_always_driver(BlockDriverId("drv", "", 1, 1)) is True
    assert registry.is_checked_always_driver("drv:2") is False
    assert registry.is_checked_always_driver(None) is False
    assert registry.branch_constructs["if:1"] == ({0, 1}, (("top", 0),))


def test_walk_metadata_tracks_file_default_nettype_and_deferred_queues() -> None:
    walk = WalkMetadata()
    assert walk.current_file_uses_default_nettype_none() is False
    with pytest.raises(RuntimeError):
        walk.set_current_file_default_nettype_none(True)

    walk.set_current_file("a.sv")
    walk.set_current_file_default_nettype_none(True)
    assert walk.current_file_uses_default_nettype_none() is True

    loc = {"file": "a.sv", "line": 2, "col": 1}
    event = ResetStyleEvent(
        module_name="m",
        style=ResetStyle.SYNC,
        is_stated=True,
        evidence=frozenset({"rst"}),
        location=loc,
    )
    walk.register_reset_style_event(event)
    scope = Scope("module", "m")
    walk.record_hierarchical_use(scope, ["u_sub"], "sig", loc, {"read": True})
    walk.unresolved_references.append(UnresolvedReference("x", ResolutionStatus.UNRESOLVED_UNDECLARED, loc))

    assert walk.reset_style_events == [event]
    assert walk.pending_hierarchical_uses == [(scope, ["u_sub"], "sig", loc, {"read": True})]
    assert len(walk.unresolved_references) == 1


def test_symbol_table_delegates_to_injected_sub_registries() -> None:
    hierarchy = HierarchyRegistry()
    drivers = DriverRegistry()
    walk = WalkMetadata()
    table = SymbolTable(hierarchy=hierarchy, drivers=drivers, walk=walk)

    loc = {"file": "top.sv", "line": 1, "col": 1}
    table.register_module_reference("sub", loc)
    table.record_driver_kind(BlockDriverId("d1", "", 1, 1), DriverKind.COMBINATIONAL)
    table.set_current_file("top.sv")
    table.pending_hierarchical_uses = []

    assert table.hierarchy is hierarchy
    assert table.drivers is drivers
    assert table.walk is walk
    assert hierarchy.module_references == [("sub", loc)]
    assert drivers.driver_kind(BlockDriverId("d1", "", 1, 1)) is DriverKind.COMBINATIONAL
    assert walk.current_file == "top.sv"
    assert table.pending_hierarchical_uses is walk.pending_hierarchical_uses
