"""Records the expressions of each instance body into a `ModuleCombosRecord` while the width walk visits them.

The walk calls `begin_body` before it visits a body it has not seen the kind of, `note_instance` for a body of a kind it
has seen (that instance only points at the combination), and `observe` for every node it visits. An expression is stored
under the module and combination of the body being walked and the generate scope it is in. Source text is named with
`source_keys`, so a compilation and a syntax-only parse agree on the name, and text a macro wrote is named by the macro
use and where the text was written."""
from __future__ import annotations

import pyslang as sl

from ...source_keys.keys import ModuleKey, module_key, source_key
from ..call_bindings import call_arguments
from .slices import Wanted
from ..generate.arms import arm_of_block
from ..generate.conditions import condition_entries, constant_entry, default_entries
from ..generate.operand_values import OperandEvaluator
from ..limits.effects import parameter_free
from .model import Combination, ExpressionEntry, ExpressionKey, ModuleCombinations, ModuleCombosRecord
from ..port_bindings import port_bindings
from ..symbol_origin import origin_of
from ..type_origin import TypeOrigin

_EXPLICIT_CONVERSION = sl.ConversionKind.Explicit
_DECLARED_KINDS = frozenset({sl.SymbolKind.Variable, sl.SymbolKind.Net, sl.SymbolKind.Parameter})


_CONSTANT_SYMBOL_KINDS = frozenset({sl.SymbolKind.Parameter, sl.SymbolKind.EnumValue})
_GENERATE_KINDS = frozenset({sl.SymbolKind.GenerateBlock, sl.SymbolKind.GenerateBlockArray})
# the syntax a generate block sits under inside its construct: the `else` of an `if`, a `case` item
_CONDITION_PARENTS = frozenset({sl.SyntaxKind.ElseClause, sl.SyntaxKind.StandardCaseItem, sl.SyntaxKind.DefaultCaseItem})


def _packed_ranges(node_type: object) -> tuple[tuple[int, int], ...]:
    """The packed dimensions of a type as (left, right), outermost first. The resolved type is read, so a typedef gives the
    ranges of the type it names. They are kept for a bare name and for an element select (the element of an unpacked array,
    which the select of its bits is judged against); a named constant keeps none."""
    found = []
    current = node_type.canonicalType
    while current.kind == sl.SymbolKind.PackedArrayType:
        found.append((current.range.left, current.range.right))
        current = current.elementType.canonicalType
    return tuple(found)


def _has_ranges(node: object) -> bool:
    """Whether the entry of `node` keeps the packed ranges of its type: a signal named by itself and the element an unpacked
    array's select picks. A named constant keeps none: its type depends on how its value was given (an override makes the same
    32 bits a vector in one instance and a plain integer in another), and no select of a constant is judged."""
    if node.kind == sl.ExpressionKind.NamedValue:
        return node.symbol.kind not in _CONSTANT_SYMBOL_KINDS
    return node.kind == sl.ExpressionKind.ElementSelect


def _instances_in(array: object) -> int:
    """The number of instances in an instance array, the dimensions below it multiplied in."""
    count = 1
    current = array
    while current is not None and current.kind == sl.SymbolKind.InstanceArray:
        count *= len(current.elements)
        current = current.elements[0] if len(current.elements) else None
    return count


def _value_of(node: object, context: object | None) -> object | None:
    """The compile-time value of an expression in this body, or None when nothing gave it one (an unset value is not constant).
    A name that stands for a parameter or an enum member has the value the compiler gave that symbol in this instance. Any
    other expression has the value the compiler kept, and when it kept none the value is worked out here: the compiler
    keeps a value only on an expression something evaluated, and what evaluates it differs between a compilation of the
    whole set and the replay of one file, so the kept value alone would depend on which one made the record."""
    if node.kind == sl.ExpressionKind.NamedValue:
        symbol = node.symbol
        value = symbol.value if symbol.kind in _CONSTANT_SYMBOL_KINDS else None
    else:
        value = node.constant
        if value is None and context is not None:
            value = node.eval(sl.EvalContext(context))  # an expression that is not constant has no value: the result is unset
    return value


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
        self._operands = OperandEvaluator()  # asks the compiler about the operands of a generate construct that slang keeps no expression for
        self._modules: dict[tuple[int, int], ModuleKey | None] = {}  # definition location -> module key
        self._combinations: dict[tuple[ModuleKey, tuple], int] = {}
        self._current: Combination | None = None
        self._prefix = ""
        self._generates: dict[str, bool] = {}  # body-relative path of each generate block seen in the current body -> whether it is uninstantiated
        self._conditions_seen: set[tuple] = set()  # the generate constructs of the current body whose operands are recorded
        self._array_sizes: dict[str, int] = {}  # path of each instance array of the current body -> its number of instances
        self._symbol: object | None = None  # the symbol whose expressions come next
        self._scope: str | None = None  # its generate scope, worked out when an expression asks
        self._worked_out = False
        self._context: object | None = None
        self._context_for: object | None = None
        # the packed ranges of each type read so far: the same few types name thousands of expressions, and reading a type's
        # dimensions asks the compiler each time. The type is the key, so it stays alive as long as its entry.
        self._ranges_by_type: dict[object, tuple[tuple[int, int], ...]] = {}

    def _ranges_of(self, node_type: object) -> tuple[tuple[int, int], ...]:
        """The packed dimensions of `node_type` (see `_packed_ranges`), read from the compiler once for each type."""
        found = self._ranges_by_type.get(node_type)
        if found is None:
            found = self._ranges_by_type[node_type] = _packed_ranges(node_type)
        return found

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
        self._conditions_seen = set()
        self._array_sizes = {}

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
            if node.kind in _GENERATE_KINDS:
                self._record_generate_arm(node)
                self._record_generate_condition(node)
            elif node.kind == sl.SymbolKind.InstanceArray and node.name:
                self._array_sizes[node.hierarchicalPath] = _instances_in(node)
            elif node.kind == sl.SymbolKind.Instance:
                self._record_ports(node)
            elif node.kind in _DECLARED_KINDS:
                self._record_declared(node)
                if node.kind == sl.SymbolKind.Parameter and node.isOverridden:
                    self._record_default(node)
            return
        if not isinstance(node, sl.Expression):
            return
        if self._watch and node.kind == sl.ExpressionKind.HierarchicalValue:
            if self._outside_body(node):
                self._record.saw_outward_reference = True
            if self._key is not None and not node.symbol.hierarchicalPath.startswith(self._prefix + "."):
                self._uses_outside.add(self._key)
                self._record.names_outside_instance = True
        if self._symbol is not None and self._symbol.kind == sl.SymbolKind.Parameter and self._symbol.isOverridden:
            return  # the value an instantiation gave is written in the instantiating module, which records it
        if node.kind == sl.ExpressionKind.Call:
            self._record_call(node)
        if node.kind == sl.ExpressionKind.Conversion and node.conversionKind != _EXPLICIT_CONVERSION:
            return
        if node.kind == sl.ExpressionKind.Assignment and node.left.sourceRange == node.sourceRange:
            return  # the assignment the compiler wraps an output port's connection in has the text of the connection: the connection is recorded itself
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
        ranges = self._ranges_of(node_type) if _has_ranges(node) else ()
        entry = constant_entry(node_type.bitWidth, bool(node_type.isSigned), _value_of(node, self._context_of_symbol()), from_value, ranges)
        scope = self._scope_of_symbol()
        if scope is None:
            return  # in a generate block no instance elaborates: its expressions have no width
        self._current.add(scope, (key, is_name), entry)

    def _context_of_symbol(self) -> object:
        symbol = self._symbol
        if symbol is None:
            return None
        if self._context_for is not symbol:
            scope = symbol if symbol.isScope else symbol.parentScope
            self._context = sl.ASTContext(scope, sl.LookupLocation.max) if scope is not None else None
            self._context_for = symbol
        return self._context

    def _record_ports(self, instance: object) -> None:
        """The ports of an instance, under the key of its name: the compiler's ports for this combination, which a connection
        site reads by the name it wrote. An instance in a generate block no instance elaborates has none."""
        syntax = instance.syntax
        name = None if syntax is None else syntax.decl.name
        key = None if name is None else source_key(self._manager, name.range)
        if key is None or (self._keep is not None and (key, True) not in self._keep):
            return
        scope = self._scope_of_symbol()
        if scope is None:
            return
        child = self._module_of(instance.body)
        context = self._context_of_symbol()

        def entry_of(node: object) -> ExpressionEntry:
            from_value = node.kind == sl.ExpressionKind.NamedValue and origin_of(node.symbol) is TypeOrigin.FROM_VALUE
            ranges = self._ranges_of(node.type) if _has_ranges(node) else ()
            return constant_entry(node.type.bitWidth, bool(node.type.isSigned), _value_of(node, context), from_value, ranges)

        self._current.add_ports(scope, (key, True), port_bindings(instance, child, entry_of, self._array_size_of(instance)))

    def _record_call(self, call: object) -> None:
        """The formal each actual argument of a call is passed to, under the key of the actual's text: what the called function or
        task declares for it in this combination. A call in a generate block no instance elaborates has none."""
        scope = self._scope_of_symbol()
        if scope is None:
            return
        for operand, binding in call_arguments(call):
            key = source_key(self._manager, operand.sourceRange)
            is_name = operand.kind == sl.ExpressionKind.NamedValue
            if key is not None and (self._keep is None or (key, is_name) in self._keep):
                self._current.add_argument(scope, (key, is_name), binding)

    def _array_size_of(self, instance: object) -> int:
        """The number of instances in the array `instance` is an element of, 1 when it is not an element of one."""
        depth = len(instance.arrayPath)
        if not depth:
            return 1
        return self._array_sizes.get(instance.hierarchicalPath.rsplit("[", depth)[0], 1)

    def _record_default(self, parameter: object) -> None:
        """The operands of the default of a parameter that an instantiation overrode: slang binds the value it was given and
        never the default, so they are recorded from the syntax (see `generate/conditions.py`)."""
        scope = self._scope_of_symbol()
        if scope is None:
            return
        for key, entry in default_entries(parameter, self._manager, self._operands, self._wants):
            if self._keep is None or key in self._keep:
                self._current.add(scope, key, entry)

    def _record_generate_arm(self, block: object) -> None:
        """Whether the combination elaborates the arm of its construct that `block` is the body of. A loop is a block array with a
        block for each iteration: the array makes the arm known and an iteration that runs elaborates it."""
        arm = arm_of_block(block, self._manager)
        if arm is None:
            return
        if block.kind == sl.SymbolKind.GenerateBlockArray:
            self._current.add_arm(arm, False)
        else:
            self._current.add_arm(arm, not block.isUninstantiated)

    def _record_generate_condition(self, block: object) -> None:
        """The operands of the condition or the bounds of the generate construct that made `block`. slang keeps no expression
        for them, so they are recorded from the syntax, in the scope that holds the construct. The blocks of one `if`, `else`
        or `case` share their construct: it is recorded once."""
        if self._current is None or block.syntax is None:
            return
        construct = block.syntax if block.kind == sl.SymbolKind.GenerateBlockArray else block.syntax.parent
        if construct is not None and construct.kind in _CONDITION_PARENTS:
            construct = construct.parent
        seen_key = source_key(self._manager, construct.sourceRange) if construct is not None else None
        if seen_key is None or seen_key in self._conditions_seen:
            return
        self._conditions_seen.add(seen_key)
        scope = self._scope_enclosing(block)
        if scope is None:
            return
        for key, entry in condition_entries(block, self._manager, self._operands, self._wants):
            if self._keep is None or key in self._keep:
                self._current.add(scope, key, entry)

    def _wants(self, key: ExpressionKey) -> bool:
        """Whether a reader looks up the expression under `key` in the module being walked."""
        return self._keep is None or key in self._keep

    def _scope_enclosing(self, block: object) -> str | None:
        """The generate scope that holds the construct `block` belongs to, "" when it is in none, None when that scope is
        not elaborated."""
        return self._innermost_generate([part for part in self._relative(block.hierarchicalPath).split(".") if part][:-1])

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
        self._current.add(scope, (key, True), constant_entry(symbol_type.bitWidth, bool(symbol_type.isSigned), None, False))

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
            scope = self._innermost_generate([part for part in self._relative(path).split(".") if part])
        self._scope, self._worked_out = scope, True
        return scope

    def _innermost_generate(self, parts: list[str]) -> str | None:
        """The innermost generate scope among the path `parts` (body-relative, outermost first): "" when none, None when
        that scope is not elaborated."""
        while parts:
            candidate = ".".join(parts)
            if candidate in self._generates:
                return None if self._generates[candidate] else candidate
            parts.pop()
        return ""
