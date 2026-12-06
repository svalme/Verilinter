"""Slang compilation and iterative instance-body walk that populate an `ElaboratedWidths` record.

Implicit conversions are skipped: they carry the width the context forced, while the operand under them keeps its
own. Walks visit one instance body at a time, bounded by slang's instance depth limit and `_MAX_BODIES_PER_MODULE`,
so endless instantiation hierarchies and diverging parameter trees terminate cleanly."""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pyslang as sl

from .elaborated_widths import ElaboratedWidths, _normal_path
from .parameter_invariance import ParameterFlow
from .type_origin import TypeOrigin

_EXPLICIT_CONVERSION = sl.ConversionKind.Explicit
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


def _origin_of(symbol: object) -> TypeOrigin | None:
    """How the type of a named constant came about, or None for a name that is not a parameter or an enum member.

    A parameter or localparam with no type and no range takes the type of its final value,
    which an override can change, so nobody declared its width (`FROM_VALUE`). A member of an enum with no base
    type has the base type `int`, which the language supplies (`LANGUAGE_DEFAULT`). Anything else with a
    type or a range written on it has `WRITTEN`."""
    kind = symbol.kind
    if kind == sl.SymbolKind.EnumValue:
        syntax = symbol.type.syntax
        no_base = syntax is not None and syntax.kind == sl.SyntaxKind.EnumType and syntax.baseType is None
        return TypeOrigin.LANGUAGE_DEFAULT if no_base else TypeOrigin.WRITTEN
    if kind == sl.SymbolKind.Parameter:
        syntax = symbol.declaredType.typeSyntax
        from_value = syntax is not None and syntax.kind == sl.SyntaxKind.ImplicitType and not syntax.dimensions
        return TypeOrigin.FROM_VALUE if from_value else TypeOrigin.WRITTEN
    return None


def _options_bag(defines: list[str] | None) -> "sl.Bag":
    bag = sl.Bag()
    if defines:
        preprocessor = sl.PreprocessorOptions()
        preprocessor.predefines = list(defines)
        bag.preprocessorOptions = preprocessor
    return bag


def _body_key(body: object, flow: ParameterFlow) -> tuple:
    """What an instance body's expressions depend on: its module and its width-affecting parameter values (and types)."""
    definition = body.definition
    location = definition.location
    width_params = flow.width_affecting(definition, body.parameters)
    parameters = tuple(
        (
            parameter.name,
            str(parameter.targetType.type) if parameter.kind == sl.SymbolKind.TypeParameter else str(parameter.value),
        )
        for parameter in body.parameters
        if parameter.name in width_params
    )
    return (definition.name, location.buffer.id, location.offset, parameters)


def _first_of_its_kind(seen: set[tuple], body: object, flow: ParameterFlow) -> tuple | None:
    """The key of the body the first time a body of this module and width-affecting parameters is asked about, else None.
    An instance tree that branches (a module that instantiates itself twice) has exponentially many bodies below
    slang's depth limit but one kind of body per parameter assignment, so each kind is walked once."""
    key = _body_key(body, flow)
    if key in seen:
        return None
    seen.add(key)
    return key


class _WidthWalker:
    """Ephemeral walk state for populating one `ElaboratedWidths` record from a slang compilation."""

    def __init__(self, record: ElaboratedWidths, only_path: str | None = None) -> None:
        self._record = record
        self._only_path = only_path  # when set, only the expressions of this file are recorded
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
        while pending:
            body, depth = pending.pop()
            if depth >= _MAX_INSTANCE_DEPTH:
                continue  # slang reports the endless hierarchy; below this depth nothing is elaborated
            key = _first_of_its_kind(seen, body, flow)
            if key is None:
                continue  # the same module with the same width-affecting parameters records the same expressions again
            module = key[:3]
            if walked.get(module, 0) >= _MAX_BODIES_PER_MODULE:
                location = body.definition.location
                self._record.add_limited_module(
                    body.definition.name,
                    self._path_of(location, manager),
                    manager.getLineNumber(location),
                    manager.getColumnNumber(location),
                )
                continue  # a tree whose every path has other parameters has no end; its bodies are not walked further
            walked[module] = walked.get(module, 0) + 1
            body.visit(callback(depth, True, body.definition.name))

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
        self._add(node, manager)
        return None

    def _add(self, node: object, manager: sl.SourceManager) -> None:
        if not isinstance(node, sl.Expression):
            return
        if node.kind == sl.ExpressionKind.Conversion and node.conversionKind != _EXPLICIT_CONVERSION:
            return
        source_range = node.sourceRange
        start = source_range.start
        if start == sl.SourceLocation.NoLocation:
            return
        path = self._path_of(start, manager)
        if not path or (self._only_path is not None and path != self._only_path):
            return
        end = source_range.end
        if manager.isMacroLoc(end):
            return
        node_type = node.type
        if node_type is None or not node_type.isIntegral:
            return
        span = (path, start.offset, end.offset)
        is_name = node.kind == sl.ExpressionKind.NamedValue
        origin = _origin_of(node.symbol) if is_name else None
        self._record.add_expression((span, is_name), node_type.bitWidth, bool(node_type.isSigned), origin)


def build_elaborated_widths(
    paths: Iterable[str | Path],
    include_dirs: list[str] | None = None,
    defines: list[str] | None = None,
    with_expressions: bool = True,
) -> ElaboratedWidths:
    """Parse `paths` under one source manager, elaborate them together and record every expression (and, with
    `with_expressions=False`, only the port connections: the whole-set record the analysis stores answers nothing else)."""
    source_manager = sl.SourceManager()
    for directory in include_dirs or []:
        if Path(directory).is_dir():
            source_manager.addUserDirectories(directory)
    bag = _options_bag(defines)
    trees = [sl.SyntaxTree.fromFile(str(path), source_manager, options=bag) for path in paths]
    return build_from_trees(trees, bag, with_expressions=with_expressions)


def build_from_trees(
    trees: list,
    bag: "sl.Bag",
    with_connections: bool = True,
    only_path: str | Path | None = None,
    with_expressions: bool = True,
) -> ElaboratedWidths:
    """Elaborate trees that share one source manager and record every expression. A tree may be added to
    several compilations, so a package parsed once serves every file compiled against it. With `only_path`
    only the expressions of that file are recorded. Without `with_expressions` no expression is recorded and the
    walk does not enter one: an instance lies in a scope, never inside an expression or a statement."""
    record = ElaboratedWidths()
    normalized_only = _normal_path(only_path) if only_path is not None else None
    compilation = sl.Compilation(bag)
    for tree in trees:
        compilation.addSyntaxTree(tree)
        record.file_count += 1
    record.error_count = sum(1 for d in compilation.getAllDiagnostics() if d.isError())
    manager = compilation.sourceManager
    root = compilation.getRoot()
    flow = ParameterFlow.from_compilation(compilation, root)
    _WidthWalker(record, only_path=normalized_only)._walk(root, manager, flow, with_connections, with_expressions)
    return record
