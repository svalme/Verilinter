# src/pkg/semantic/symbol_table.py
from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

from .driver_registry import DriverRegistry
from .hierarchy_registry import HierarchyRegistry
from .package_resolver import PackageResolver
from .scope import Scope
from .stage2_records import Stage2Records
from .symbol import Symbol
from .walk_metadata import WalkMetadata
from ..vocabulary.symbols.scope_kind import ScopeKind

if TYPE_CHECKING:
    from ..vocabulary.findings.location import Location
    from .driver_kind import DriverKind
    from .models.instance_record import InstanceRecord
    from .models.reset_style_event import ResetStyleEvent
    from .resolution import UnresolvedReference


class SymbolTable:
    """Manages scopes, design-unit registries, and composed semantic sub-registries.

    Composed sub-registries:
    - `hierarchy` (`HierarchyRegistry`): module references, instantiation edges, instances, width/recursion hooks.
    - `drivers` (`DriverRegistry`): driver kinds, checked always drivers, and branching constructs.
    - `walk` (`WalkMetadata`): current file, default_nettype tracking, reset-style events, deferred/unresolved queues.
    """

    def __init__(
        self,
        *,
        hierarchy: HierarchyRegistry | None = None,
        drivers: DriverRegistry | None = None,
        walk: WalkMetadata | None = None,
    ) -> None:
        self.packages: dict[str, list[Scope]] = {}  # package name -> all scopes defining it, across files
        self.global_scope: Scope = Scope(kind=ScopeKind.GLOBAL)
        self.global_scope.packages = self.packages
        self.scopes: list[Scope] = [self.global_scope]  # registry - all scopes ever created
        self._scope_stack: list[Scope] = [self.global_scope]  # traversal stack
        self.modules: dict[str, list[Scope]] = {}  # module name -> all scopes defining it, across files
        self.primitives: set[str] = set()  # user-defined primitive (UDP) names, across files
        self.module_ports: dict[str, list[dict]] = {}  # modules declared in other files: name -> [{file, ports}]
        self.hierarchy: HierarchyRegistry = hierarchy if hierarchy is not None else HierarchyRegistry()
        self.drivers: DriverRegistry = drivers if drivers is not None else DriverRegistry()
        self.walk: WalkMetadata = walk if walk is not None else WalkMetadata()
        self.stage2: Stage2Records = Stage2Records()

    # ------------------------------------------------------------------
    # Hierarchy sub-registry forwarding
    # ------------------------------------------------------------------

    @property
    def module_references(self) -> list[tuple[str, Location]]:
        return self.hierarchy.module_references

    @module_references.setter
    def module_references(self, value: list[tuple[str, Location]]) -> None:
        self.hierarchy.module_references = value

    @property
    def instantiation_edges(self) -> list[tuple[str, str, Location]]:
        return self.hierarchy.instantiation_edges

    @instantiation_edges.setter
    def instantiation_edges(self, value: list[tuple[str, str, Location]]) -> None:
        self.hierarchy.instantiation_edges = value

    @property
    def instantiations(self) -> list[InstanceRecord]:
        return self.hierarchy.instantiations

    @instantiations.setter
    def instantiations(self, value: list[InstanceRecord]) -> None:
        self.hierarchy.instantiations = value

    @property
    def recursion_check(self) -> Callable[[Sequence[str]], bool] | None:
        return self.hierarchy.recursion_check

    @recursion_check.setter
    def recursion_check(self, value: Callable[[Sequence[str]], bool] | None) -> None:
        self.hierarchy.recursion_check = value

    @property
    def connection_widths_skipped(self) -> bool:
        return self.hierarchy.connection_widths_skipped

    @connection_widths_skipped.setter
    def connection_widths_skipped(self, value: bool) -> None:
        self.hierarchy.connection_widths_skipped = value

    def register_module_reference(self, name: str, location: Location) -> None:
        self.hierarchy.register_module_reference(name, location)

    def register_instantiation_edge(self, from_module: str, to_module: str, location: Location) -> None:
        self.hierarchy.register_instantiation_edge(from_module, to_module, location)

    def register_instantiation(self, record: InstanceRecord | dict[str, object]) -> None:
        self.hierarchy.register_instantiation(record)

    # ------------------------------------------------------------------
    # Driver & control-flow sub-registry forwarding
    # ------------------------------------------------------------------

    @property
    def driver_kinds(self) -> dict[str, DriverKind]:
        return self.drivers.driver_kinds

    @driver_kinds.setter
    def driver_kinds(self, value: dict[str, DriverKind]) -> None:
        self.drivers.driver_kinds = value

    @property
    def checked_always_drivers(self) -> set[str]:
        return self.drivers.checked_always_drivers

    @checked_always_drivers.setter
    def checked_always_drivers(self, value: set[str]) -> None:
        self.drivers.checked_always_drivers = value

    @property
    def branch_constructs(self) -> dict[str, tuple[set[int] | None, tuple[tuple[str, int], ...]]]:
        return self.drivers.branch_constructs

    @branch_constructs.setter
    def branch_constructs(self, value: dict[str, tuple[set[int] | None, tuple[tuple[str, int], ...]]]) -> None:
        self.drivers.branch_constructs = value

    def record_driver_kind(self, driver_id: str, kind: DriverKind) -> None:
        self.drivers.record_driver_kind(driver_id, kind)

    def record_checked_always_driver(self, driver_id: str) -> None:
        self.drivers.record_checked_always_driver(driver_id)

    def is_checked_always_driver(self, driver_id: str | None) -> bool:
        return self.drivers.is_checked_always_driver(driver_id)

    def driver_kind(self, driver_id: str | None) -> DriverKind | None:
        return self.drivers.driver_kind(driver_id)

    def register_branch_construct(
        self,
        construct_id: str,
        required_branches: set[int] | None,
        parent_signature: tuple[tuple[str, int], ...] = (),
    ) -> None:
        self.drivers.register_branch_construct(construct_id, required_branches, parent_signature)

    # ------------------------------------------------------------------
    # Per-file walk metadata & deferred queue forwarding
    # ------------------------------------------------------------------

    @property
    def current_file(self) -> str | None:
        return self.walk.current_file

    @current_file.setter
    def current_file(self, value: str | None) -> None:
        self.walk.current_file = value

    @property
    def reset_style_events(self) -> list[ResetStyleEvent]:
        return self.walk.reset_style_events

    @reset_style_events.setter
    def reset_style_events(self, value: list[ResetStyleEvent]) -> None:
        self.walk.reset_style_events = value

    @property
    def pending_hierarchical_uses(self) -> list[tuple[Scope, list[str], str, Location | None, dict[str, object]]]:
        return self.walk.pending_hierarchical_uses

    @pending_hierarchical_uses.setter
    def pending_hierarchical_uses(
        self, value: list[tuple[Scope, list[str], str, Location | None, dict[str, object]]]
    ) -> None:
        self.walk.pending_hierarchical_uses = value

    @property
    def unresolved_references(self) -> list[UnresolvedReference]:
        return self.walk.unresolved_references

    @unresolved_references.setter
    def unresolved_references(self, value: list[UnresolvedReference]) -> None:
        self.walk.unresolved_references = value

    def set_current_file(self, path: str) -> None:
        self.walk.set_current_file(path)

    def set_current_file_default_nettype_none(self, enabled: bool) -> None:
        self.walk.set_current_file_default_nettype_none(enabled)

    def current_file_uses_default_nettype_none(self) -> bool:
        return self.walk.current_file_uses_default_nettype_none()

    def register_reset_style_event(self, event: ResetStyleEvent) -> None:
        self.walk.register_reset_style_event(event)

    def record_hierarchical_use(
        self,
        scope: Scope,
        segments: list[str],
        member: str,
        location: Location | None,
        use_kwargs: dict[str, object],
    ) -> None:
        self.walk.record_hierarchical_use(scope, segments, member, location, use_kwargs)

    # ------------------------------------------------------------------
    # Scope tree & design-unit registries
    # ------------------------------------------------------------------

    def set_width_record(self, record: object | None) -> None:
        """Keep the file's width record on the global scope, where the walk rules reach it from any scope."""
        self.global_scope.width_record = record

    def new_scope(
        self,
        kind: str,
        name: str | None = None,
        parent: Scope | None = None,
        location: Location | None = None,
    ) -> Scope:
        """Create a new scope, add it to the registry, and push it onto the traversal stack."""
        if parent is None:
            parent = self._scope_stack[-1] if self._scope_stack else None

        scope = Scope(kind=kind, name=name, location=location)
        scope.file = self.walk.current_file
        scope.packages = self.packages
        scope.set_parent(parent)
        self.scopes.append(scope)
        self._scope_stack.append(scope)
        return scope

    def pop_scope(self) -> None:
        """Exit the current scope, returning to the parent."""
        assert len(self._scope_stack) > 1, (
            f"pop_scope called with only global scope on stack - "
            f"unbalanced push/pop in visitor (current: {self._scope_stack[-1]})"
        )
        self._scope_stack.pop()

    def register_module(self, name: str, scope: Scope) -> None:
        """Record a module definition. Appends if the name was already registered."""
        self.modules.setdefault(name, []).append(scope)

    def register_package(self, name: str, scope: Scope) -> None:
        """Record a package definition. Appends if the name was already registered.

        Kept separate from `modules` -- pyslang represents `package`/`module`
        declarations with the same wrapper class, distinguishable only by
        `.kind`, so a package must not be registered as a module or it would
        pollute UNDEFINED_MODULE/DUPLICATE_MODULE's module registry.
        """
        self.packages.setdefault(name, []).append(scope)

    def register_primitive(self, name: str) -> None:
        """Record a user-defined primitive (UDP) declaration by name."""
        self.primitives.add(name)

    def lookup_module(self, name: str) -> Scope | None:
        """Return the first scope for a named module, or None if not yet seen."""
        scopes = self.modules.get(name)
        return scopes[0] if scopes else None

    def lookup_package(self, name: str) -> Scope | None:
        """Return the first scope for a named package, or None if no walked or seeded file declares it.
        Name resolution goes through `Scope.lookup_package_member`, which looks in every scope declaring
        the package; this returns one scope for callers that need the package itself (its subroutines)."""
        return self.package_resolver().scope(name)

    def package_resolver(self) -> PackageResolver:
        """The resolver over this table's package registry."""
        return PackageResolver(self.packages)

    def is_duplicate_module(self, name: str) -> bool:
        """Return True if more than one file defines a module with this name."""
        return len(self.modules.get(name, [])) > 1

    def lookup_from_scope(self, name: str, scope: Scope | None = None) -> Symbol | None:
        """Lookup a symbol starting from the given scope upwards, then through the imports in effect
        there (see `Scope.lookup_hierarchical`, which is the one implementation)."""
        if scope is None:
            return None
        return Scope.lookup_hierarchical(scope, name)

    def lookup_qualified(self, path: list[str]) -> Symbol | None:
        """Navigate scope tree by name path from global, then look up the final symbol.

        e.g. ["top", "sub", "clk"] -> navigate global->top->sub, look up "clk".
        """
        if not path:
            return None
        current: Scope | None = self.global_scope
        for segment in path[:-1]:
            current = next((c for c in current.children if c.name == segment), None)
            if current is None:
                return None
        return current.lookup(path[-1])

    def lookup_global(self, name: str) -> Symbol | None:
        """Depth-first search from the global scope through the entire scope tree, with no depth limit. Each
        scope is searched once, so a tree that loops back ends."""
        visited: set[Scope] = set()  # holds the scopes themselves, which hash by identity and so stay alive while listed
        pending: list[Scope] = [self.global_scope]
        while pending:
            scope = pending.pop()
            if scope is None or scope in visited:
                continue
            visited.add(scope)

            lookup_fn = getattr(scope, "lookup", None)
            if callable(lookup_fn):
                found = lookup_fn(name)
                if found:
                    return found
            pending.extend(reversed(getattr(scope, "children", ())))  # visit the children in order
        return None
