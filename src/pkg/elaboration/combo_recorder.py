"""Records the expressions of each instance body into a `ModuleCombosRecord` while the width walk visits them.

The walk calls `begin_body` before it visits a body it has not seen the kind of, `note_instance` for a body of a kind it
has seen (that instance only points at the combination), and `observe` for every node it visits. An expression is stored
under the module and combination of the body being walked and the generate scope it is in. Source text is named with
`source_keys`, so a compilation and a syntax-only parse agree on the name, and text a macro wrote is named by the macro
use and where the text was written."""
from __future__ import annotations

import pyslang as sl

from ..source_keys.keys import ModuleKey, module_key, source_key
from .combos_slices import Wanted
from .limit_effects import parameter_free
from .module_combos import Combination, ExpressionKey, ModuleCombinations, ModuleCombosRecord
from .symbol_origin import origin_of
from .type_origin import TypeOrigin

_EXPLICIT_CONVERSION = sl.ConversionKind.Explicit
_DECLARED_KINDS = frozenset({sl.SymbolKind.Variable, sl.SymbolKind.Net, sl.SymbolKind.Parameter})


_CONSTANT_SYMBOL_KINDS = frozenset({sl.SymbolKind.Parameter, sl.SymbolKind.EnumValue})


def _constant_of(node: object) -> int | None:
    """The compile-time integer value of an expression in this body, or None when it has none or has an x or z digit.
    A name that stands for a parameter or an enum member has the value the compiler gave that symbol in this instance. The
    compiler keeps a value on any other expression only when something evaluated it, so for those the answer is what it
    kept, and None when it kept none."""
    if node.kind == sl.ExpressionKind.NamedValue:
        symbol = node.symbol
        value = symbol.value if symbol.kind in _CONSTANT_SYMBOL_KINDS else None
    else:
        value = node.constant
    if value is None or value.hasUnknown():
        return None
    integer = value.value
    return int(integer) if isinstance(integer, sl.SVInt) else None


class ComboRecorder:
    """Ephemeral state of recording one compilation's combinations."""

    def __init__(
        self,
        record: ModuleCombosRecord,
        manager: sl.SourceManager,
        wanted: Wanted | None = None,
        watch_hierarchical: bool = False,
        promoted: bool = False,
    ) -> None:
        self._record = record
        self._watch = watch_hierarchical
        self._promoted = promoted  # the modules are replayed below an ancestor: a name may go up to the ancestor's instance
        self._boundary = ""  # the instance path below which a name stays inside what is replayed
        self._key: tuple[ModuleKey, tuple] | None = None
        self._uses_outside: set[tuple[ModuleKey, tuple]] = set()  # modules and parameters whose body names something outside it
        self._shadow: Combination | None = None  # when a later body of a known module is read only to compare it
        self._wanted = wanted  # the expressions to record for each module; None records every one
        self._keep: set[ExpressionKey] | None = None  # those of the module being walked
        self._manager = manager
        self._modules: dict[tuple[int, int], ModuleKey | None] = {}  # definition location -> module key
        self._combinations: dict[tuple[ModuleKey, tuple], int] = {}
        self._current: Combination | None = None
        self._prefix = ""
        self._generates: dict[str, bool] = {}  # body-relative path of each generate block seen in the current body -> whether it is uninstantiated
        self._symbol: object | None = None  # the symbol whose expressions come next
        self._scope: str | None = None  # its generate scope, worked out when an expression asks
        self._worked_out = False

    def _outside_body(self, node: object) -> bool:
        """Whether a hierarchical name reaches something outside the instance being recorded. A name that goes down into
        the instance's own children has the value its pinned parameters give it; one that goes up or across depends on
        the instances around it."""
        return not node.symbol.hierarchicalPath.startswith(self._boundary + ".")

    def _module_of(self, body: object) -> ModuleKey | None:
        location = body.definition.location
        found = (location.buffer.id, location.offset)
        if found not in self._modules:
            self._modules[found] = module_key(self._manager, body.definition.syntax)
        return self._modules[found]

    def _combination_index(self, module: ModuleKey, found: ModuleCombinations, params: tuple) -> tuple[int, bool]:
        index = self._combinations.get((module, params))
        if index is not None:
            return index, False
        index = len(found.combinations)
        found.combinations.append(Combination(params))
        self._combinations[(module, params)] = index
        return index, True

    def begin_body(self, body: object, params: tuple) -> None:
        """Start recording the expressions of `body`, the first body of its module and parameters."""
        module = self._module_of(body)
        self._current = None
        self._symbol = None
        if module is None:
            return
        self._keep = None if self._wanted is None else self._wanted.get(module, set())
        found = self._record.module(module)
        index, _ = self._combination_index(module, found, params)
        found.instances[body.hierarchicalPath] = index
        self._current = found.combinations[index]
        self._start(body, module, params)

    def _start(self, body: object, module: ModuleKey, params: tuple) -> None:
        self._prefix = body.hierarchicalPath
        # the replayed ancestor is `<top>.<instance>`: a name that stays inside it has the value its pinned parameters give
        self._boundary = ".".join(self._prefix.split(".")[:2]) if self._promoted else self._prefix
        self._key = (module, params)
        self._generates = {}

    def begin_shadow(self, body: object, params: tuple) -> bool:
        """Read a later body of a module that names something outside its own instance, to compare it with the first one.
        False when the module names nothing outside itself: its bodies cannot differ, and the body is not read."""
        module = self._module_of(body)
        index = self._combinations.get((module, params)) if module is not None else None
        if index is None or (module, params) not in self._uses_outside:
            return False
        self._keep = None if self._wanted is None else self._wanted.get(module, set())
        self._shadow = Combination(params)
        self._current = self._shadow
        self._symbol = None
        self._start(body, module, params)
        return True

    def mark_capped(self, body: object, path: str, line: int, column: int) -> None:
        """The walk reached its cap on the module of `body`: keep where the module is declared for the warning."""
        module = self._module_of(body)
        if module is not None:
            self._record.module(module).capped_at = (path, line, column)

    def mark_limited(self, body: object) -> None:
        """The walk reached its cap on the module of `body`, the first body walked of it: its combinations are incomplete.
        The expressions of that body whose width cannot depend on a parameter keep their width in every body."""
        module = self._module_of(body)
        if module is None:
            return
        found = self._record.module(module)
        found.limited = True
        keep = None if self._wanted is None else self._wanted.get(module, set())
        first = [True]

        def mark(node: object) -> object:
            if isinstance(node, sl.Symbol) and node.kind == sl.SymbolKind.InstanceBody:
                if first[0]:
                    first[0] = False
                    return None
                return sl.VisitAction.Skip  # a nested body is read for its own module
            if isinstance(node, sl.Expression) and node.type is not None and node.type.isIntegral and parameter_free(node):
                key = source_key(self._manager, node.sourceRange)
                if key is not None:
                    item = (key, node.kind == sl.ExpressionKind.NamedValue)
                    if keep is None or item in keep:
                        found.parameter_free.add(item)
            return None

        body.visit(mark)

    def end_body(self) -> None:
        if self._shadow is not None and self._key is not None:
            module, params = self._key
            first = self._record.module(module).combinations[self._combinations[(module, params)]]
            if first.scopes != self._shadow.scopes:
                self._record.ancestor_collision = True
            self._shadow = None
        self._current = None
        self._symbol = None

    def note_instance(self, body: object, params: tuple) -> None:
        """An instance whose module and parameters were already walked: it uses that combination."""
        module = self._module_of(body)
        if module is None:
            return
        found = self._record.module(module)
        index = self._combinations.get((module, params))
        if index is not None:
            found.instances[body.hierarchicalPath] = index

    def observe(self, node: object) -> None:
        if self._current is None:
            return
        if isinstance(node, sl.Symbol):
            self._symbol = node
            self._worked_out = False
            if node.kind == sl.SymbolKind.GenerateBlock:
                self._generates[self._relative(node.hierarchicalPath)] = bool(node.isUninstantiated)
            elif node.kind in _DECLARED_KINDS:
                self._record_declared(node)
            return
        if not isinstance(node, sl.Expression):
            return
        if self._watch and node.kind == sl.ExpressionKind.HierarchicalValue:
            if self._outside_body(node):
                self._record.saw_outward_reference = True
            if self._key is not None and not node.symbol.hierarchicalPath.startswith(self._prefix + "."):
                self._uses_outside.add(self._key)
        if self._symbol is not None and self._symbol.kind == sl.SymbolKind.Parameter and self._symbol.isOverridden:
            return  # the value an instantiation gave is written in the instantiating module, which records it
        if node.kind == sl.ExpressionKind.Conversion and node.conversionKind != _EXPLICIT_CONVERSION:
            return
        node_type = node.type
        if node_type is None or not node_type.isIntegral:
            return
        key = source_key(self._manager, node.sourceRange)
        if key is None:
            return
        is_name = node.kind == sl.ExpressionKind.NamedValue
        if self._keep is not None and (key, is_name) not in self._keep:
            return
        from_value = node.kind == sl.ExpressionKind.NamedValue and origin_of(node.symbol) is TypeOrigin.FROM_VALUE
        entry = (node_type.bitWidth, bool(node_type.isSigned), _constant_of(node), from_value)
        scope = self._scope_of_symbol()
        if scope is None:
            return  # in a generate block no instance elaborates: its expressions have no width
        self._current.add(scope, (key, is_name), entry)

    def note_array(self, key: tuple[str, int, int], sizes: tuple[int, ...]) -> None:
        """The unpacked dimension sizes of the array declared at `key` in the body being walked."""
        if self._current is not None:
            self._current.add_array(key, sizes)

    def _record_declared(self, symbol: object) -> None:
        """The width of a variable, net or parameter that is declared with a value (`logic [3:0] x = expr;`): the value
        is assigned to the declared name, so the name is the left side of the assignment and has the declared type. The
        name is keyed by the text of the declarator's name, as the site of the assignment keys it."""
        syntax = symbol.syntax
        if syntax is None or getattr(syntax, "initializer", None) is None:
            return
        symbol_type = symbol.type
        if symbol_type is None or not symbol_type.isIntegral:
            return
        key = source_key(self._manager, syntax.name.range)
        scope = self._scope_of_symbol()
        if key is None or scope is None or (self._keep is not None and (key, True) not in self._keep):
            return
        self._current.add(scope, (key, True), (symbol_type.bitWidth, bool(symbol_type.isSigned), None, False))

    def _relative(self, path: str) -> str:
        if path == self._prefix:
            return ""
        return path[len(self._prefix) + 1 :] if path.startswith(self._prefix + ".") else path

    def _scope_of_symbol(self) -> str | None:
        """The innermost generate scope of the symbol being walked, "" when it is in none, None when that scope is not
        elaborated."""
        if self._worked_out:
            return self._scope
        scope: str | None = ""
        symbol = self._symbol
        if self._generates and symbol is not None:
            path = symbol.hierarchicalPath
            if not symbol.isScope and symbol.name:
                path = path.rpartition(".")[0]
            parts = [part for part in self._relative(path).split(".") if part]
            while parts:
                candidate = ".".join(parts)
                if candidate in self._generates:
                    scope = None if self._generates[candidate] else candidate
                    break
                parts.pop()
        self._scope, self._worked_out = scope, True
        return scope
