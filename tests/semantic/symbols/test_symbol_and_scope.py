"""Symbol and Scope: declaration, lookup and import resolution."""
import pytest
from unittest.mock import Mock
from src.pkg.semantic.symbol import Symbol
from src.pkg.vocabulary.symbols.scope_kind import ScopeKind
from src.pkg.semantic.scope import Scope
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.vocabulary.findings.location import Location
from tests.support.symbol_table_fixtures import mock_location, scope, symbol_table


@pytest.fixture
def symbol(mock_location: Location) -> Symbol:
    """Fixture for a Symbol instance."""
    st = Symbol(name="test_var", kind="variable")
    st.add_declaration(mock_location)
    return st


class TestSymbol:
    """Test cases for the Symbol class."""

    def test_symbol_initializes_with_correct_attributes(self, mock_location: Location) -> None:
        """Test that Symbol initializes with correct attributes."""
        sym = Symbol(name="my_var", kind="variable")
        sym.add_declaration(mock_location)
        
        assert sym.name == "my_var"
        assert sym.kind == "variable"
        assert sym.declarations == [mock_location]
        assert sym.uses == []
        assert sym.scope is None

    def test_symbol_initializes_with_default_flags(self, mock_location: Location) -> None:
        """Test that Symbol initializes with its flags cleared."""
        sym = Symbol(name="x", kind="variable")
        sym.add_declaration(mock_location)
        
        assert sym.is_port is False
        assert sym.is_read is False
        assert sym.is_written is False

    def test_set_scope_assigns_scope(self, symbol: Symbol, scope: Scope) -> None:
        """Test that set_scope() assigns a Scope to the symbol."""
        symbol.set_scope(scope)
        
        assert symbol.scope == scope

    def test_add_declaration_appends_location(self, symbol: Symbol, mock_location: Location) -> None:
        """Test that add_declaration() appends a location."""
        new_loc = Mock(spec=Location)
        new_loc.line = 50
        new_loc.col = 5
        
        symbol.add_declaration(new_loc)
        
        assert len(symbol.declarations) == 2
        assert symbol.declarations[1] == new_loc

    def test_add_use_appends_location(self, symbol: Symbol, mock_location: Location) -> None:
        """Test that add_use() appends a location to uses."""
        symbol.add_use(mock_location)
        
        assert len(symbol.uses) == 1
        assert symbol.uses[0] == mock_location

    def test_add_use_with_read_flag(self, symbol: Symbol, mock_location: Location) -> None:
        """Test that add_use() with read=True sets is_read."""
        symbol.add_use(mock_location, read=True)
        
        assert symbol.is_read is True
        assert symbol.is_written is False

    def test_add_use_with_write_flag(self, symbol: Symbol, mock_location: Location) -> None:
        """Test that add_use() with write=True sets is_written."""
        symbol.add_use(mock_location, write=True)
        
        assert symbol.is_written is True
        assert symbol.is_read is False

    def test_add_use_with_read_and_write_flags(self, symbol: Symbol, mock_location: Location) -> None:
        """Test that add_use() with both flags sets both."""
        symbol.add_use(mock_location, read=True, write=True)
        
        assert symbol.is_read is True
        assert symbol.is_written is True

    def test_add_use_accumulates_flags(self, symbol: Symbol, mock_location: Location) -> None:
        """Test that multiple add_use() calls accumulate flags."""
        loc1 = Mock(spec=Location)
        loc2 = Mock(spec=Location)
        
        symbol.add_use(loc1, read=True)
        symbol.add_use(loc2, write=True)
        
        assert symbol.is_read is True
        assert symbol.is_written is True
        assert len(symbol.uses) == 2

    def test_is_declared_true_when_has_declarations(self, symbol: Symbol) -> None:
        """Test that is_declared returns True when symbol has declarations."""
        assert symbol.is_declared is True

    def test_is_declared_false_when_no_declarations(self, mock_location: Location) -> None:
        """Test that is_declared returns False when symbol has no declarations."""
        sym = Symbol(name="x", kind="variable")
        
        assert sym.is_declared is False

    def test_is_declared_true_after_add_declaration(self, mock_location: Location) -> None:
        """Test that is_declared returns True after add_declaration()."""
        sym = Symbol(name="x", kind="variable")
        assert sym.is_declared is False
        sym.add_declaration(mock_location)
        assert sym.is_declared is True


class TestScope:
    """Test cases for the Scope class."""

    def test_scope_initializes_with_correct_attributes(self) -> None:
        """Test that Scope initializes with correct attributes."""
        scope = Scope(kind="module", name="top")
        
        assert scope.kind == "module"
        assert scope.name == "top"
        assert scope.parent is None
        assert scope.symbols == {}

    def test_scope_initializes_without_name(self) -> None:
        """Test that Scope can be initialized without a name."""
        scope = Scope(kind=ScopeKind.BLOCK)

        assert scope.kind is ScopeKind.BLOCK
        assert scope.name is None

    def test_scope_initializes_with_empty_imports(self) -> None:
        scope = Scope(kind="module", name="top")
        assert scope.imports == []

    def test_add_import_records_wildcard_import(self) -> None:
        scope = Scope(kind="module", name="top")
        scope.add_import("my_pkg", None)
        assert scope.imports == [("my_pkg", None)]

    def test_add_import_records_explicit_import(self) -> None:
        scope = Scope(kind="module", name="top")
        scope.add_import("my_pkg", "FOO")
        assert scope.imports == [("my_pkg", "FOO")]

    def test_scope_initializes_with_parent(self) -> None:
        """Test that Scope can be initialized with a parent."""
        parent = Scope(kind="module", name="parent")
        child = Scope(kind="block", name="child")
        child.set_parent(parent)
        
        assert child.parent == parent

    def test_define_adds_symbol_to_scope(self, scope: Scope, symbol: Symbol) -> None:
        """Test that define() adds a Symbol to the scope."""
        scope.define(symbol)
        
        assert "test_var" in scope.symbols
        assert scope.symbols["test_var"] == symbol

    def test_define_upgrades_implicit_symbol_when_declaration_arrives(self, mock_location: Location) -> None:
        scope = Scope(kind="module", name="top")
        implicit = Symbol(name="sig", kind="implicit_net")
        implicit.add_use(mock_location, read=True)
        scope.define(implicit)

        declared = Symbol(name="sig", kind="variable")
        declared.add_declaration(mock_location)
        scope.define(declared)

        merged = scope.lookup("sig")
        assert merged is not None
        assert merged.kind == "variable"
        assert merged.is_declared

    def test_define_preserves_port_metadata_when_symbols_merge(self, mock_location: Location) -> None:
        scope = Scope(kind="module", name="top")
        first = Symbol(name="clk", kind="variable")
        first.is_port = True
        first.add_declaration(mock_location)
        scope.define(first)

        second = Symbol(name="clk", kind="variable")
        second.add_use(mock_location, read=True)
        scope.define(second)

        merged = scope.lookup("clk")
        assert merged is not None
        assert merged.is_port is True

    def test_lookup_finds_symbol_in_current_scope(self, scope: Scope, symbol: Symbol) -> None:
        """Test that lookup() finds a Symbol in the current scope."""
        scope.define(symbol)
        
        found = scope.lookup("test_var")
        
        assert found == symbol

    def test_lookup_returns_none_for_missing_symbol(self, scope: Scope) -> None:
        """Test that lookup() returns None for a missing symbol."""
        found = scope.lookup("nonexistent")
        
        assert found is None

    def test_lookup_prefers_local_symbol_over_parent(self, mock_location: Location) -> None:
        """Test that lookup() returns local symbol before checking parent."""
        parent = Scope(kind="module", name="parent")
        child = Scope(kind="block", name="child")

        sym_parent = Symbol(name="x", kind="variable")
        sym_parent.add_declaration(mock_location)
        sym_child = Symbol(name="x", kind="variable")
        sym_child.add_declaration(mock_location)

        parent.define(sym_parent)
        child.define(sym_child)
        
        found = child.lookup("x")
        
        assert found == sym_child


# ---------------------------------------------------------------------------
# New: Scope.children and set_parent registration
# ---------------------------------------------------------------------------

class TestScopeChildren:
    """Tests for Scope.children tracking via set_parent."""

    def test_scope_initializes_with_empty_children(self) -> None:
        scope = Scope(kind="module", name="top")
        assert scope.children == []

    def test_set_parent_registers_child_in_parent_children(self) -> None:
        parent = Scope(kind="module", name="top")
        child = Scope(kind=ScopeKind.BLOCK)
        child.set_parent(parent)
        assert child in parent.children

    def test_set_parent_does_not_duplicate_children(self) -> None:
        parent = Scope(kind="module", name="top")
        child = Scope(kind=ScopeKind.BLOCK)
        child.set_parent(parent)
        child.set_parent(parent)
        assert parent.children.count(child) == 1

    def test_set_parent_none_does_not_add_to_children(self) -> None:
        parent = Scope(kind="module", name="top")
        child = Scope(kind=ScopeKind.BLOCK)
        child.set_parent(None)
        assert parent.children == []

    def test_new_scope_registers_child_with_parent(self, symbol_table=None) -> None:
        st = SymbolTable()
        module = st.new_scope(kind="module", name="top")
        always = st.new_scope(kind=ScopeKind.BLOCK)
        assert always in module.children

    def test_multiple_children_all_registered(self) -> None:
        st = SymbolTable()
        module = st.new_scope(kind="module", name="top")
        a1 = st.new_scope(kind=ScopeKind.BLOCK)
        st.pop_scope()
        a2 = st.new_scope(kind=ScopeKind.BLOCK)
        assert a1 in module.children
        assert a2 in module.children


# ---------------------------------------------------------------------------
# lookup_from_scope with package imports
# ---------------------------------------------------------------------------

class TestImportResolution:
    """Tests for Scope.imports / SymbolTable.lookup_from_scope's package fallback."""

    def test_wildcard_import_resolves_package_symbol(self) -> None:
        st = SymbolTable()
        package_scope = st.new_scope(kind="package", name="my_pkg")
        foo = Symbol(name="FOO", kind="parameter")
        foo.add_declaration({"line": 1, "col": 1})
        package_scope.define(foo)
        st.register_package("my_pkg", package_scope)
        st.pop_scope()

        module_scope = st.new_scope(kind="module", name="top")
        module_scope.add_import("my_pkg", None)

        assert st.lookup_from_scope("FOO", module_scope) is foo

    def test_explicit_import_resolves_named_symbol_only(self) -> None:
        st = SymbolTable()
        package_scope = st.new_scope(kind="package", name="my_pkg")
        foo = Symbol(name="FOO", kind="parameter")
        foo.add_declaration({"line": 1, "col": 1})
        bar = Symbol(name="BAR", kind="parameter")
        bar.add_declaration({"line": 2, "col": 1})
        package_scope.define(foo)
        package_scope.define(bar)
        st.register_package("my_pkg", package_scope)
        st.pop_scope()

        module_scope = st.new_scope(kind="module", name="top")
        module_scope.add_import("my_pkg", "FOO")

        assert st.lookup_from_scope("FOO", module_scope) is foo
        assert st.lookup_from_scope("BAR", module_scope) is None

    def test_local_declaration_shadows_import(self) -> None:
        st = SymbolTable()
        package_scope = st.new_scope(kind="package", name="my_pkg")
        pkg_foo = Symbol(name="FOO", kind="parameter")
        pkg_foo.add_declaration({"line": 1, "col": 1})
        package_scope.define(pkg_foo)
        st.register_package("my_pkg", package_scope)
        st.pop_scope()

        module_scope = st.new_scope(kind="module", name="top")
        module_scope.add_import("my_pkg", None)
        local_foo = Symbol(name="FOO", kind="variable")
        local_foo.add_declaration({"line": 5, "col": 1})
        module_scope.define(local_foo)

        assert st.lookup_from_scope("FOO", module_scope) is local_foo

    def test_import_of_unknown_package_resolves_to_none(self) -> None:
        st = SymbolTable()
        module_scope = st.new_scope(kind="module", name="top")
        module_scope.add_import("not_declared_here", None)

        assert st.lookup_from_scope("FOO", module_scope) is None

    def test_import_is_visible_from_nested_child_scope(self) -> None:
        st = SymbolTable()
        package_scope = st.new_scope(kind="package", name="my_pkg")
        foo = Symbol(name="FOO", kind="parameter")
        foo.add_declaration({"line": 1, "col": 1})
        package_scope.define(foo)
        st.register_package("my_pkg", package_scope)
        st.pop_scope()

        module_scope = st.new_scope(kind="module", name="top")
        module_scope.add_import("my_pkg", None)
        always_scope = st.new_scope(kind=ScopeKind.BLOCK)

        assert st.lookup_from_scope("FOO", always_scope) is foo


# ---------------------------------------------------------------------------
# lookup_qualified
# ---------------------------------------------------------------------------

class TestLookupQualified:
    """Tests for SymbolTable.lookup_qualified."""

    def _sym(self, name: str) -> Symbol:
        s = Symbol(name=name, kind="variable")
        s.add_declaration({"line": 1, "col": 1})
        return s

    def test_navigates_to_nested_scope_and_finds_symbol(self) -> None:
        st = SymbolTable()
        top = st.new_scope(kind="module", name="top")
        sub = st.new_scope(kind="module", name="sub")
        sym = self._sym("clk")
        sub.define(sym)

        found = st.lookup_qualified(["top", "sub", "clk"])
        assert found is sym

    def test_returns_none_on_bad_intermediate_segment(self) -> None:
        st = SymbolTable()
        st.new_scope(kind="module", name="top")

        found = st.lookup_qualified(["top", "nonexistent", "clk"])
        assert found is None

    def test_returns_none_on_empty_path(self) -> None:
        st = SymbolTable()
        found = st.lookup_qualified([])
        assert found is None

    def test_single_segment_looks_up_in_global(self) -> None:
        st = SymbolTable()
        sym = self._sym("g")
        st.global_scope.define(sym)

        found = st.lookup_qualified(["g"])
        assert found is sym

    def test_returns_none_when_symbol_missing_in_target_scope(self) -> None:
        st = SymbolTable()
        st.new_scope(kind="module", name="top")

        found = st.lookup_qualified(["top", "missing"])
        assert found is None


# ---------------------------------------------------------------------------
# lookup_global
# ---------------------------------------------------------------------------

class TestLookupGlobal:
    """Tests for SymbolTable.lookup_global."""

    def _sym(self, name: str) -> Symbol:
        s = Symbol(name=name, kind="variable")
        s.add_declaration({"line": 1, "col": 1})
        return s

    def test_finds_symbol_in_global_scope(self) -> None:
        st = SymbolTable()
        sym = self._sym("g")
        st.global_scope.define(sym)

        found = st.lookup_global("g")
        assert found is sym

    def test_finds_symbol_in_nested_scope(self) -> None:
        st = SymbolTable()
        st.new_scope(kind="module", name="top")
        always = st.new_scope(kind=ScopeKind.BLOCK)
        sym = self._sym("deep")
        always.define(sym)

        found = st.lookup_global("deep")
        assert found is sym

    def test_finds_symbol_in_sibling_module(self) -> None:
        st = SymbolTable()
        mod_a = st.new_scope(kind="module", name="a")
        sym = self._sym("sig")
        mod_a.define(sym)
        st.pop_scope()
        st.new_scope(kind="module", name="b")

        found = st.lookup_global("sig")
        assert found is sym

    def test_returns_none_when_not_found_anywhere(self) -> None:
        st = SymbolTable()
        st.new_scope(kind="module", name="top")

        found = st.lookup_global("nowhere")
        assert found is None


class TestScopeFunctionResult:
    """`Scope.function_result` is the variable that holds a function's result."""

    def test_the_symbol_named_like_the_function_is_its_result_when_marked_as_the_return_variable(self) -> None:
        scope = Scope("function", "f")
        result = Symbol(name="f", kind="variable")
        result.is_function_return = True
        scope.define(result)
        assert scope.function_result() is result

    def test_a_symbol_named_like_the_function_that_is_not_the_return_variable_is_not_the_result(self) -> None:
        scope = Scope("function", "f")
        scope.define(Symbol(name="f", kind="variable"))
        assert scope.function_result() is None

    def test_a_scope_with_no_name_or_no_such_symbol_has_no_result(self) -> None:
        assert Scope("function", None).function_result() is None
        assert Scope("function", "f").function_result() is None


def test_a_scope_kind_given_as_text_is_parsed_and_an_unknown_one_is_rejected() -> None:
    assert Scope(kind="module").kind is ScopeKind.MODULE
    with pytest.raises(ValueError):
        Scope(kind="always")
