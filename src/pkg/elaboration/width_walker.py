"""Slang compilation and iterative instance-body walk that populate an `ElaboratedWidths` record.

Implicit conversions are skipped: they carry the width the context forced, while the operand under them keeps its
own. Walks visit one instance body at a time, bounded by slang's instance depth limit and `_MAX_BODIES_PER_MODULE`,
so endless instantiation hierarchies and diverging parameter trees terminate cleanly."""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pyslang as sl

from .combo_recorder import ComboRecorder
from .combos_slices import Wanted
from .elaborated_widths import ElaboratedWidths, _normal_path
from ..source_keys.keys import source_key
from .module_combos import ModuleCombinations, ModuleCombosRecord
from .limit_effects import names_something, parameter_free
from .parameter_invariance import DefinitionKey, ParameterFlow, definition_key
from .symbol_origin import origin_of

_EXPLICIT_CONVERSION = sl.ConversionKind.Explicit
_ARRAY_SYMBOL_KINDS = frozenset({sl.SymbolKind.Variable, sl.SymbolKind.Net})
# Slang sizes an operator expression at the width its context wants, so its type says nothing of the width the
# expression has of its own (`p | q` of two 4-bit operands connected to a 5-bit port is typed 5 bits).
_CONTEXT_SIZED_KINDS = frozenset({sl.ExpressionKind.BinaryOp, sl.ExpressionKind.UnaryOp, sl.ExpressionKind.ConditionalOp})
_MAX_BODIES_PER_MODULE = 10_000  # distinct parameter assignments of one module walked; a module past it is reported, never dropped silently
_MAX_INSTANCE_DEPTH = sl.CompilationOptions().maxInstanceDepth  # slang's own limit on nested instances


def _connected_width(expression: object) -> int | None:
    """The width of the expression a port connection names, or None when slang gives it none of its own. Slang wraps
    an input's expression in an implicit conversion to the port type and an output's in an assignment; the width
    wanted is the written expression's."""
    node = expression
    if node is not None and node.kind == sl.ExpressionKind.Assignment:
        node = node.left
    while node is not None and node.kind == sl.ExpressionKind.Conversion and node.conversionKind != _EXPLICIT_CONVERSION:
        node = node.operand
    if node is None or not node.type.isIntegral or node.kind in _CONTEXT_SIZED_KINDS:
        return None
    return node.type.bitWidth


def _options_bag(defines: list[str] | None) -> "sl.Bag":
    bag = sl.Bag()
    if defines:
        preprocessor = sl.PreprocessorOptions()
        preprocessor.predefines = list(defines)
        bag.preprocessorOptions = preprocessor
    return bag


def top_bag(defines: list[str] | None, tops: Iterable[str]) -> "sl.Bag":
    """Options that make each module of `tops` a top of the compilation and no other."""
    bag = _options_bag(defines)
    options = sl.CompilationOptions()
    options.topModules = set(tops)
    bag.compilationOptions = options
    return bag


def type_spelling(parameter: object) -> str:
    """The text of the type a type parameter holds, as an instantiation can give it back: the name or spelling slang prints,
    or, when that names another parameter (`parent.T`), the type that parameter holds."""
    text = str(parameter.targetType.type)
    return str(parameter.targetType.type.canonicalType) if "." in text else text


def _body_key(body: object, flow: ParameterFlow) -> tuple:
    """What an instance body's expressions depend on: its module and its width-affecting parameter values (and types)."""
    definition = body.definition
    location = definition.location
    width_params = flow.width_affecting(definition, body.parameters)
    parameters = tuple(
        (
            parameter.name,
            type_spelling(parameter) if parameter.kind == sl.SymbolKind.TypeParameter else str(parameter.value),
        )
        for parameter in body.parameters
        if parameter.name in width_params
    )
    return (definition.name, location.buffer.id, location.offset, parameters)


def _first_of_its_kind(seen: set[tuple], body: object, flow: ParameterFlow) -> tuple[tuple, bool]:
    """The key of the body, and whether this is the first time a body of this module and width-affecting parameters is
    asked about. An instance tree that branches (a module that instantiates itself twice) has exponentially many bodies below
    slang's depth limit but one kind of body per parameter assignment, so each kind is walked once."""
    key = _body_key(body, flow)
    if key in seen:
        return key, False
    seen.add(key)
    return key, True


class _WidthWalker:
    """Ephemeral walk state for populating one `ElaboratedWidths` record from a slang compilation."""

    def __init__(
        self,
        record: ElaboratedWidths,
        only_path: str | None = None,
        combos: ComboRecorder | None = None,
        keep_expressions: bool = True,
        only_modules: frozenset[str] | None = None,
        pass_through: frozenset[str] = frozenset(),
        compare_duplicates: bool = False,
    ) -> None:
        self._record = record
        self._compare_duplicates = compare_duplicates  # read a later body of a module that names outside itself, to compare it
        self._keep_expressions = keep_expressions  # False: the expressions go to `combos` only, not to the record itself
        self._combos = combos  # records the expressions of each module under each parameter combination, when asked
        self._only_path = only_path  # when set, only the expressions of this file are recorded
        self._only_modules = only_modules  # when set, the body of any other module is not walked
        self._pass_through = pass_through  # modules whose body is entered to find the instances in it and records nothing
        self._buffer_paths: dict[object, str] = {}

    def _walk(
        self,
        root: object,
        manager: sl.SourceManager,
        flow: ParameterFlow,
        with_connections: bool = True,
        with_expressions: bool = True,
    ) -> None:
        """Record every expression, and with `with_connections` every port connection, one instance body at a time.
        A single visit of the whole root descends through every nested instance, so an endless hierarchy (slang stops
        it at its instance depth limit) exhausts the native stack; here a visit stops at the next instance body, which
        is queued with its depth. An instance's own expressions (its port connections) are visited with the instance
        that holds it, and its connection is recorded under the module whose body holds it."""
        pending: list[tuple[object, int]] = []

        def callback(depth: int, own_body: bool, parent_module: str | None):
            first = [own_body]  # a body visit begins at the body itself, which is not queued again

            def visit(node: object) -> object:
                if isinstance(node, sl.Symbol):
                    kind = node.kind
                    if kind == sl.SymbolKind.InstanceBody:
                        if first[0]:
                            first[0] = False
                            return None
                        pending.append((node, depth + 1))
                        return sl.VisitAction.Skip
                    if with_connections and kind == sl.SymbolKind.Instance and parent_module is not None:
                        # an element of an instance array has no name of its own: it is found by the array's
                        self._add_instance(node, parent_module, node.arrayName)
                if not with_expressions:
                    # nothing to record in an expression or a statement, and no instance or body lies inside one
                    return sl.VisitAction.Skip if isinstance(node, (sl.Expression, sl.Statement)) else None
                return self._visit(node, manager)

            return visit

        root.visit(callback(-1, False, None))
        seen: set[tuple] = set()
        walked: dict[tuple, int] = {}  # module -> distinct parameter assignments walked
        walked_definitions: set[DefinitionKey] = set()
        first_bodies: dict[DefinitionKey, object] = {}  # the first body walked of each definition
        capped: set[DefinitionKey] = set()
        while pending:
            body, depth = pending.pop()
            if depth >= _MAX_INSTANCE_DEPTH:
                continue  # slang reports the endless hierarchy; below this depth nothing is elaborated
            if self._only_modules is not None and body.definition.name not in self._only_modules:
                if body.definition.name in self._pass_through:
                    body.visit(callback(depth, True, body.definition.name))
                continue
            key, is_new = _first_of_its_kind(seen, body, flow)
            if not is_new:
                if self._combos is not None:
                    self._combos.note_instance(body, key[3])
                    if self._compare_duplicates and self._combos.begin_shadow(body, key[3]):
                        body.visit(callback(depth, True, body.definition.name))
                        self._combos.end_body()
                continue  # the same module with the same width-affecting parameters records the same expressions again
            module = key[:3]
            if walked.get(module, 0) >= _MAX_BODIES_PER_MODULE:
                location = body.definition.location
                capped.add(definition_key(body.definition))
                where = (self._path_of(location, manager), manager.getLineNumber(location), manager.getColumnNumber(location))
                self._record.add_limited_module(body.definition.name, *where)
                if self._combos is not None:
                    self._combos.mark_capped(body, *where)
                continue  # a tree whose every path has other parameters has no end; its bodies are not walked further
            walked[module] = walked.get(module, 0) + 1
            walked_definitions.add(definition_key(body.definition))
            first_bodies.setdefault(definition_key(body.definition), body)
            if self._combos is not None:
                self._combos.begin_body(body, key[3])
            body.visit(callback(depth, True, body.definition.name))
            if self._combos is not None:
                self._combos.end_body()
        if capped:
            self._record_limit_effects(flow, capped, walked_definitions, first_bodies, manager, with_expressions)

    def _record_limit_effects(
        self,
        flow: ParameterFlow,
        capped: set[DefinitionKey],
        walked: set[DefinitionKey],
        first_bodies: dict[DefinitionKey, object],
        manager: sl.SourceManager,
        with_expressions: bool,
    ) -> None:
        """Mark the definitions whose widths the cap left incomplete: those that reached it and those that take
        width-affecting parameter values from them. Where expressions are recorded, the expressions of such a
        definition whose width cannot depend on a parameter stay established; they are found in the first body walked."""
        for key in flow.limit_reach(capped, walked):
            definition = flow.definitions.get(key)
            syntax = getattr(definition, "syntax", None)
            if syntax is None:
                continue
            extent = syntax.sourceRange
            path = self._path_of(extent.start, manager)
            if not path:
                continue  # a definition written by a macro has no span of its own
            self._record.limit_effects.add_affected(definition.name, path, extent.start.offset, extent.end.offset)
            body = first_bodies.get(key)
            if self._combos is not None and body is not None:
                self._combos.mark_limited(body)
            if with_expressions and body is not None and (self._only_path is None or path == self._only_path):
                self._mark_parameter_free_expressions(body, manager)

    def _mark_parameter_free_expressions(self, body: object, manager: sl.SourceManager) -> None:
        first = [True]

        def mark_expression(node: object) -> object:
            if isinstance(node, sl.Symbol) and node.kind == sl.SymbolKind.InstanceBody:
                if first[0]:
                    first[0] = False
                    return None
                return sl.VisitAction.Skip  # a nested body is read for its own definition
            if isinstance(node, sl.Expression):
                found = self._expression_key(node, manager)
                if found is not None and parameter_free(node):
                    self._record.limit_effects.add_parameter_free(found[0])
            return None

        body.visit(mark_expression)

    def _add_instance(self, instance: object, parent_module: str, name: str) -> None:
        for connection in instance.portConnections:
            if connection.port.kind == sl.SymbolKind.InterfacePort:
                continue  # an interface port connects an interface, which has no data type to compare
            port_type = connection.port.type
            if not port_type.isIntegral:
                continue
            expression_width = _connected_width(connection.expression)
            self._record.add_connection(parent_module, name, connection.port.name, port_type.bitWidth, expression_width)

    def _path_of(self, location: object, manager: sl.SourceManager) -> str:
        """The normalized path of the file a location is in, or "" for a macro expansion. A buffer is a file or an
        expansion, so the answer is worked out once per buffer."""
        path = self._buffer_paths.get(location.buffer)
        if path is None:
            path = "" if manager.isMacroLoc(location) else _normal_path(manager.getFileName(location))
            self._buffer_paths[location.buffer] = path
        return path

    def _visit(self, node: object, manager: sl.SourceManager) -> object:
        """Record an expression. A record of one file skips the packages declared in other files: their
        expressions are not recorded, and slang elaborates only what the file names."""
        if self._only_path is not None and isinstance(node, sl.Symbol) and node.kind == sl.SymbolKind.Package:
            if self._path_of(node.location, manager) != self._only_path:
                return sl.VisitAction.Skip
        if self._combos is not None:
            self._combos.observe(node)
        if self._keep_expressions:
            self._add(node, manager)
        if isinstance(node, sl.Symbol) and node.kind in _ARRAY_SYMBOL_KINDS:
            self._add_array(node, manager)
        return None

    def _add_array(self, symbol: object, manager: sl.SourceManager) -> None:
        """Record the unpacked dimension sizes of a declared variable or net in this instance body, so a reader that
        needs the size of an array reads the one of the instance and not the one the declared default parameter gives."""
        dimensions = getattr(symbol.syntax, "dimensions", None)
        if not dimensions:
            return  # no unpacked dimension is written on the declarator: the cheap test that most declarations end at
        sizes: list[int] = []
        array_type = symbol.type
        while array_type is not None and array_type.kind == sl.SymbolKind.FixedSizeUnpackedArrayType:
            sizes.append(array_type.range.width)
            array_type = array_type.elementType
        if not sizes:
            return
        location = symbol.location
        path = self._path_of(location, manager)
        if not path or (self._only_path is not None and path != self._only_path):
            return
        key = (path, manager.getLineNumber(location), manager.getColumnNumber(location))
        self._record.add_array(key, location.offset, names_something(dimensions), tuple(sizes))
        if self._combos is not None:
            self._combos.note_array(key, tuple(sizes))

    def _expression_key(self, node: sl.Expression, manager: sl.SourceManager) -> tuple[tuple[tuple[str, int, int], bool], object] | None:
        """The record key of an expression (its span and whether it is a name) and its type, or None for one the record
        does not hold: an implicit conversion, a macro expansion, another file, a type that is not integral."""
        if node.kind == sl.ExpressionKind.Conversion and node.conversionKind != _EXPLICIT_CONVERSION:
            return None
        source_range = node.sourceRange
        start = source_range.start
        if start == sl.SourceLocation.NoLocation:
            return None
        path = self._path_of(start, manager)
        if not path or (self._only_path is not None and path != self._only_path):
            return None
        end = source_range.end
        if manager.isMacroLoc(end):
            return None
        node_type = node.type
        if node_type is None or not node_type.isIntegral:
            return None
        return ((path, start.offset, end.offset), node.kind == sl.ExpressionKind.NamedValue), node_type

    def _add(self, node: object, manager: sl.SourceManager) -> None:
        if not isinstance(node, sl.Expression):
            return
        found = self._expression_key(node, manager)
        if found is None:
            return
        key, node_type = found
        origin = origin_of(node.symbol) if key[1] else None
        self._record.add_expression(key, node_type.bitWidth, bool(node_type.isSigned), origin)


_SET_INDEPENDENT_ERRORS = (
    sl.Diags.MissingTimeScale,
    sl.Diags.UnknownModule,
    sl.Diags.UnknownPackage,
    sl.Diags.UnknownClassOrPackage,
)


_SELECT_WIDTH_ERRORS = frozenset(
    {
        sl.Diags.ValueMustBePositive,  # a width of zero or less
        sl.Diags.ConstEvalNonConstVariable,  # a width that reads a variable
        sl.Diags.ExprMustBeIntegral,  # a real width
        sl.Diags.ValueMustNotBeUnknown,  # a width with an x or z digit
        sl.Diags.SysFuncNotConst,  # a width from a system function that is not constant
    }
)


def record_rejected_widths(compilation: "sl.Compilation", manager: sl.SourceManager, combos: ModuleCombosRecord) -> None:
    """Note, in the combination of the instance that holds it, each place where the compiler rejected the width of an indexed
    part select. The compiler reports an error once for each module and parameter values, at the first instance, and maps that
    instance to the combination the record keeps for those values. An error in an instance the record has no body for (the walk's
    cap, a module not replayed) is not noted."""
    errors = [d for d in compilation.getSemanticDiagnostics() if d.isError() and d.code in _SELECT_WIDTH_ERRORS and d.symbol is not None]
    if not errors:
        return
    where: dict[str, tuple[ModuleCombinations, int]] = {
        path: (found, index) for found in combos.modules.values() for path, index in found.instances.items()
    }
    for diagnostic in errors:
        path = diagnostic.symbol.hierarchicalPath
        while path and path not in where:
            path = path.rpartition(".")[0]  # an error inside a generate block: the instance that holds it
        key = source_key(manager, sl.SourceRange(diagnostic.location, diagnostic.location))
        if path and key is not None:
            found, index = where[path]
            found.combinations[index].rejected_widths.add(key)


def _errors_in(compilation: "sl.Compilation", manager: sl.SourceManager, paths: frozenset[str]) -> int:
    """The compile errors located in the files `paths` (by normal path). Where slang cannot resolve a name it drops the
    expression that holds it, so a record built without such an error is complete for those files. A missing time scale is
    not counted: whether it is reported depends on which of the other files are compiled with the watched ones. An unknown
    module, package or class is not counted either: no file of the set declares it, so the whole run reports it too and the
    instance has no body whose expressions could be lost."""
    count = 0
    for diagnostic in compilation.getSemanticDiagnostics():
        if not diagnostic.isError() or diagnostic.code in _SET_INDEPENDENT_ERRORS:
            continue
        location = diagnostic.location
        if manager.isMacroLoc(location):
            location = manager.getFullyOriginalLoc(location)
        if _normal_path(manager.getFileName(location)) in paths:
            count += 1
    return count


def parse_set(
    paths: Iterable[str | Path], include_dirs: list[str] | None = None, defines: list[str] | None = None
) -> tuple[sl.SourceManager, "sl.Bag", list]:
    """Parse `paths` under one source manager with the include directories and defines of a run."""
    source_manager = sl.SourceManager()
    for directory in include_dirs or []:
        if Path(directory).is_dir():
            source_manager.addUserDirectories(directory)
    bag = _options_bag(defines)
    return source_manager, bag, [sl.SyntaxTree.fromFile(str(path), source_manager, options=bag) for path in paths]


def parse_texts(sources: dict[str, str]) -> tuple["sl.Bag", list]:
    """Parse in-memory sources (name -> text) under one source manager."""
    manager = sl.SourceManager()
    bag = _options_bag(None)
    return bag, [sl.SyntaxTree.fromText(text, manager, name=name, options=bag) for name, text in sources.items()]


def build_elaborated_widths(
    paths: Iterable[str | Path],
    include_dirs: list[str] | None = None,
    defines: list[str] | None = None,
    with_expressions: bool = True,
    with_combos: bool = False,
    wanted: Wanted | None = None,
) -> ElaboratedWidths:
    """Parse `paths` under one source manager, elaborate them together and record every expression (and, with
    `with_expressions=False`, only the port connections: the whole-set record the analysis stores answers nothing else)."""
    source_manager, bag, trees = parse_set(paths, include_dirs, defines)
    return build_from_trees(trees, bag, with_expressions=with_expressions, with_combos=with_combos, wanted=wanted)


def build_from_trees(
    trees: list,
    bag: "sl.Bag",
    with_connections: bool = True,
    only_path: str | Path | None = None,
    with_expressions: bool = True,
    with_combos: bool = False,
    wanted: Wanted | None = None,
    watch_hierarchical: bool = False,
    only_modules: frozenset[str] | None = None,
    pass_through: frozenset[str] = frozenset(),
    watch_errors: frozenset[str] | None = None,
    promoted: bool = False,
) -> ElaboratedWidths:
    """Elaborate trees that share one source manager and record every expression. A tree may be added to
    several compilations, so a package parsed once serves every file compiled against it. With `only_path`
    only the expressions of that file are recorded. Without `with_expressions` no expression is recorded and the
    walk does not enter one: an instance lies in a scope, never inside an expression or a statement. With
    `with_combos` the record also holds `combos`: the expressions of each module under each distinct combination of its
    width-affecting parameters (it needs the expressions to be walked). With `wanted` (the expressions a reader looks
    up, by module) the combinations hold those only and the record itself holds no expression. With `only_modules` the
    bodies of other modules are not walked and slang's diagnostics are not collected: the caller wants the combinations of
    those modules alone, and the other modules are compiled only so that an instance of them resolves. A module of
    `pass_through` is entered to find the instances in it and records nothing. With `watch_errors` (files, by normal path)
    the combinations record also says how many compile errors lie in those files, and with `watch_hierarchical` whether an
    expression names something outside the instance that holds it. With `promoted` the modules are replayed below an
    ancestor of theirs: a name is outside only when it leaves the ancestor's instance, and a later body of a module that
    names something outside itself is read to compare it with the first (`ancestor_collision` of the combinations)."""
    if with_combos and not with_expressions:
        raise ValueError("combinations are made of expressions: with_combos needs with_expressions")
    record = ElaboratedWidths()
    normalized_only = _normal_path(only_path) if only_path is not None else None
    compilation = sl.Compilation(bag)
    for tree in trees:
        compilation.addSyntaxTree(tree)
        record.file_count += 1
    if only_modules is None:
        record.error_count = sum(1 for d in compilation.getAllDiagnostics() if d.isError())
    manager = compilation.sourceManager
    root = compilation.getRoot()
    flow = ParameterFlow.from_compilation(compilation, root)
    if with_combos:
        record.combos = ModuleCombosRecord()
    recorder = ComboRecorder(record.combos, manager, wanted, watch_hierarchical, promoted) if record.combos is not None else None
    _WidthWalker(record, only_path=normalized_only, combos=recorder, keep_expressions=wanted is None, only_modules=only_modules, pass_through=pass_through, compare_duplicates=promoted)._walk(root, manager, flow, with_connections, with_expressions)
    if record.combos is not None:
        record_rejected_widths(compilation, manager, record.combos)
    if watch_errors is not None and record.combos is not None:
        record.combos.watched_errors = _errors_in(compilation, manager, watch_errors)
    return record
