# src/pkg/semantic/scope.py
from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

from .package_resolver import PackageResolver
from ..vocabulary.symbols.scope_kind import NAME_OWNING_SCOPE_KINDS, ScopeKind
from .symbol import Symbol

if TYPE_CHECKING:
    from ..vocabulary.findings.location import Location

class Scope:
    """Represents a scope (module, block, always block, etc.) containing symbols."""

    def __init__(self, kind: ScopeKind | str, name: str | None = None, location: Location | None = None) -> None:
        self.kind = ScopeKind(kind)
        self.name = name
        self.file: str | None = None
        self.location = location  # where the scope-opening construct (e.g. module header) was declared
        self.symbols: dict[str, Symbol] = {}
        self.parent: Scope | None = None
        self.children: list[Scope] = []
        # (package_name, imported_name) pairs from `import pkg::*;`/`import pkg::name;`
        # statements appearing directly in this scope; `imported_name` is None for
        # the wildcard form. Consulted by SymbolTable.lookup_from_scope.
        self.imports: list[tuple[str, str | None]] = []
        # The symbol table's package registry (package name -> every scope declaring it), shared by
        # reference so an import resolves against packages declared in any file. None for a scope
        # built outside a symbol table.
        self.packages: dict[str, list[Scope]] | None = None
        self.fsm_models: list[object] = []
        # A module scope: the names an instance may override, in declaration order, read from the module's syntax
        # (`overridable_parameter_names`). None for a scope that is not a module or was built without that record.
        self.overridable_parameters: tuple[str, ...] | None = None
        # An `interface` definition: its signals are driven and read by the modules that connect to it.
        self.is_interface: bool = False
        # A package scope rebuilt from the corpus-wide registry for a package another input file declares; it
        # carries the package's names and subroutine formals but none of that file's uses.
        self.is_stand_in: bool = False
        # Set once a use of one of its members through a port or instance has been recorded in this file.
        self.has_visible_interface_users: bool = False
        # On the global scope: the width record slang computed for this file (`elaboration/file_width_record.py`), or
        # None when the run builds none. A rule reads it through `width_record_of`.
        self.width_record: object | None = None

    def set_parent(self, parent: Scope | None = None) -> None:
        self.parent = parent
        if parent is not None and self not in parent.children:
            parent.children.append(self)

    def define(self, symbol: Symbol) -> None:
        if symbol.name in self.symbols:
            existing = self.symbols[symbol.name]
            existing.declarations.extend(symbol.declarations)
            existing.uses.extend(symbol.uses)
            existing.use_events.extend(symbol.use_events)
            existing.is_read |= symbol.is_read
            existing.is_written |= symbol.is_written
            existing.is_port |= symbol.is_port
            if symbol.bit_width is not None:
                existing.bit_width = symbol.bit_width
            if symbol.msb is not None:
                existing.msb = symbol.msb
            if symbol.lsb is not None:
                existing.lsb = symbol.lsb
            if symbol.is_signed is not None:
                existing.is_signed = symbol.is_signed
            if symbol.value is not None:
                existing.value = symbol.value
            if symbol.initializer_text is not None:
                existing.initializer_text = symbol.initializer_text
            existing.is_localparam |= symbol.is_localparam
            existing.is_constant |= symbol.is_constant
            existing.has_declaration_initializer |= symbol.has_declaration_initializer
            # A later declaration of a port name (`output a; reg a;`) settles whether it is a net or a variable.
            if symbol.storage_kind is not None:
                existing.storage_kind = symbol.storage_kind
            if symbol.member_widths is not None:
                existing.member_widths = symbol.member_widths
            existing.use_count += symbol.use_count
            existing.read_count += symbol.read_count
            existing.write_count += symbol.write_count
            if symbol.declarations:
                existing.kind = symbol.kind
            return

        symbol.scope = self
        self.symbols[symbol.name] = symbol

    def lookup(self, name: str) -> Symbol | None:
        if name in self.symbols:
            return self.symbols[name]
        return None

    def function_result(self) -> Symbol | None:
        """The variable that holds this function's result: the symbol named like the function in its own scope,
        when it is the function's return variable."""
        result = self.lookup(self.name) if self.name else None
        return result if result is not None and result.is_function_return else None

    def lookup_hierarchical(self, name: str) -> Symbol | None:
        """The one name lookup: from this scope outward, then through imports.

        A declaration in this scope or an enclosing one always wins (ordinary shadowing), so the chain
        is walked to the end first. Only when that fails is the chain walked again for `import pkg::*;`
        and `import pkg::name;`, which resolve into the package's own scope."""
        for current in scope_chain(self):
            symbol = getattr(current, "lookup", lambda _n: None)(name)
            if symbol is not None:
                return symbol

        for current in scope_chain(self):
            for package_name, imported_name in current.imports:
                if imported_name is not None and imported_name != name:
                    continue
                found = self.lookup_package_member(package_name, name)
                if found is not None:
                    return found
        return None

    def lookup_package_member(self, package_name: str, name: str) -> Symbol | None:
        """`package_name::name`: the symbol the package declares, or None when the package or the name is
        not known to this scope's symbol table."""
        return PackageResolver(self.packages).member(package_name, name)

    def enclosing_interface(self) -> Scope | None:
        for current in scope_chain(self):
            if current.is_interface:
                return current
        return None

    def may_come_from_unseen_package(self, name: str) -> bool:
        """True when an `import pkg::*;` or `import pkg::name;` in this scope or an enclosing one could
        supply `name` from a package that no analysed file declares."""
        packages = PackageResolver(self.packages)
        for current in scope_chain(self):
            for package_name, imported_name in current.imports:
                if imported_name in (None, name) and not packages.is_declared(package_name):
                    return True
        return False

    def add_import(self, package_name: str, imported_name: str | None) -> None:
        self.imports.append((package_name, imported_name))

    def __repr__(self) -> str:
        return f"Scope: kind={self.kind}, name={self.name}, file={self.file} \nsymbols={list(self.symbols.keys())}"


def scope_chain(scope: Scope | None) -> Iterator[Scope]:
    """`scope`, then each enclosing scope up to the root. The chain ends at the root; there is no depth limit.
    A chain that loops back (a malformed tree) ends at the first scope seen twice, after every scope of the
    loop has been yielded once."""
    seen: set[Scope] = set()  # holds the scopes themselves, which hash by identity and so stay alive while listed
    current = scope
    while current is not None and current not in seen:
        seen.add(current)
        yield current
        current = getattr(current, "parent", None)


def enclosing_name_owning_scope(scope: Scope) -> Scope:
    """The nearest enclosing module, package, subroutine or global scope (the scope itself when it is one)."""
    for current in scope_chain(scope):
        if current.kind in NAME_OWNING_SCOPE_KINDS:
            return current
    return scope


class UndeclaredRecordRead(RuntimeError):
    """A rule read a width record that the run did not build, because no enabled rule declared that it needs one."""


class SkippedWidthRecord:
    """Stands in for the width record of a file when no enabled rule declares `needs_file_widths`. A read of a width
    through it stops the analysis with `UndeclaredRecordRead`, so a rule that reads widths without declaring it is
    found by the first run that enables it alone, and not by findings that quietly come out different."""

    limited_modules: frozenset[tuple[str, str, int, int]] = frozenset()

    def _refuse(self) -> "UndeclaredRecordRead":
        return UndeclaredRecordRead(
            "a rule read the elaborated widths of a file, but no enabled rule declares `needs_file_widths = True`, "
            "so the width record was not built; declare it on the rule that reads widths"
        )

    def widths_for(self, node: object, tree: object) -> object:
        raise self._refuse()

    def widths_at(self, path: object, start: int, end: int) -> object:
        raise self._refuse()

    def is_macro_expansion(self, node: object, tree: object) -> bool:
        raise self._refuse()

    def is_limit_affected(self, node: object, tree: object) -> bool:
        raise self._refuse()

    def array_sizes(self, location: object) -> object:
        raise self._refuse()


WIDTH_RECORD_SKIPPED = SkippedWidthRecord()


def width_record_of(scope: Scope | None) -> object | None:
    """The per-file width record held by the global scope above `scope`, or None."""
    for current in scope_chain(scope):
        if current.parent is None:
            return current.width_record
    return None


def enclosing_module_scope(scope: Scope | None) -> Scope | None:
    for current in scope_chain(scope):
        if getattr(current, "kind", None) == ScopeKind.MODULE:
            return current
    return None


def enclosing_function_scope(scope: Scope | None) -> Scope | None:
    for current in scope_chain(scope):
        if getattr(current, "kind", None) == ScopeKind.FUNCTION:
            return current
    return None
