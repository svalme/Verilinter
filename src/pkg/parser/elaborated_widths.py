"""Bit widths slang computes for every expression of an elaborated file set.

The record is read-only data keyed by the source span of an expression. A span visited under several
instances of one module (parameter overrides differ) keeps every width it had, so a reader can tell a
single answer from a disagreement. Implicit conversions are skipped: they carry the width the context
forced, while the operand under them keeps its own."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path

import pyslang as sl

from .parameter_invariance import find_width_affecting_parameters
from .type_origin import TypeOrigin

SpanKey = tuple[str, int, int]

_EXPLICIT_CONVERSION = sl.ConversionKind.Explicit
# Slang sizes an operator expression at the width its context wants, so its type says nothing of the width the
# expression has of its own (`p | q` of two 4-bit operands connected to a 5-bit port is typed 5 bits).
_CONTEXT_SIZED_KINDS = frozenset({sl.ExpressionKind.BinaryOp, sl.ExpressionKind.UnaryOp, sl.ExpressionKind.ConditionalOp})
_MAX_BODIES_PER_MODULE = 10_000  # distinct parameter assignments of one module walked; a module past it is reported, never dropped silently
_MAX_INSTANCE_DEPTH = sl.CompilationOptions().maxInstanceDepth  # slang's own limit on nested instances
ELABORATION_LIMIT_CODE = "ELABORATION_LIMIT"
_PAYLOAD_LAYOUT = 2  # the shape `to_payload` writes; `from_payload` refuses another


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


def _pair_order(pair: list[int | None]) -> tuple[int, int]:
    return (pair[0] or 0, -1 if pair[1] is None else pair[1])


def _options_bag(defines: list[str] | None) -> "sl.Bag":
    bag = sl.Bag()
    if defines:
        preprocessor = sl.PreprocessorOptions()
        preprocessor.predefines = list(defines)
        bag.preprocessorOptions = preprocessor
    return bag


def _width_affecting_parameters(
    definition: object,
    parameters: tuple[object, ...],
    cache: dict[tuple[int, int], frozenset[str]] | None = None,
) -> frozenset[str]:
    location = definition.location
    key = (location.buffer.id, location.offset)
    if cache is not None and key in cache:
        return cache[key]
    result = find_width_affecting_parameters(getattr(definition, "syntax", None), parameters)
    if cache is not None:
        cache[key] = result
    return result


def _body_key(body: object, cache: dict[tuple[int, int], frozenset[str]] | None = None) -> tuple:
    """What an instance body's expressions depend on: its module and its width-affecting parameter values (and types)."""
    definition = body.definition
    location = definition.location
    width_params = _width_affecting_parameters(definition, body.parameters, cache)
    parameters = tuple(
        (
            parameter.name,
            str(parameter.targetType.type) if parameter.kind == sl.SymbolKind.TypeParameter else str(parameter.value),
        )
        for parameter in body.parameters
        if parameter.name in width_params
    )
    return (definition.name, location.buffer.id, location.offset, parameters)


def _first_of_its_kind(seen: set[tuple], body: object, cache: dict[tuple[int, int], frozenset[str]] | None = None) -> bool:
    """True the first time a body of this module and width-affecting parameters is asked about. An instance tree that branches
    (a module that instantiates itself twice) has exponentially many bodies below slang's depth limit but one
    kind of body per parameter assignment, so each kind is walked once."""
    key = _body_key(body, cache)
    if key in seen:
        return False
    seen.add(key)
    return True


@lru_cache(maxsize=8192)
def _normal_text(path: str) -> str:
    # realpath, so one file has one name however it was reached (a link, a path relative to the working directory);
    # cached because the question is asked for every expression
    return os.path.normcase(os.path.realpath(path))


def _normal_path(path: str | Path) -> str:
    return _normal_text(str(path))


@dataclass(frozen=True)
class ElaboratedWidth:
    """Every width and signedness one source span had across the elaborated instances."""

    widths: frozenset[int]
    signed: frozenset[bool]
    origin: TypeOrigin | None = None  # how the type of a named constant came about, when it is one

    @property
    def width(self) -> int | None:
        """The width when every instance agrees, else None."""
        return next(iter(self.widths)) if len(self.widths) == 1 else None

    @property
    def is_signed(self) -> bool | None:
        return next(iter(self.signed)) if len(self.signed) == 1 else None


class ElaboratedWidths:
    def __init__(self) -> None:
        self._widths: dict[tuple[SpanKey, bool], set[int]] = {}
        self._signed: dict[tuple[SpanKey, bool], set[bool]] = {}
        self._origins: dict[tuple[SpanKey, bool], TypeOrigin] = {}
        # (parent module, instance name, port name) -> (port width, connected expression width) of each elaborated instance
        self._connections: dict[tuple[str, str, str], set[tuple[int, int | None]]] = {}
        self.file_count = 0
        self.error_count = 0
        self._buffer_paths: dict[object, str] = {}
        self._only_path: str | None = None  # when set, only the expressions of this file are recorded
        # modules with more distinct parameter assignments than the walk covered: (name, path, line, column) of the declaration
        self.limited_modules: set[tuple[str, str, int, int]] = set()

    @classmethod
    def build(
        cls,
        paths: Iterable[str | Path],
        include_dirs: list[str] | None = None,
        defines: list[str] | None = None,
    ) -> "ElaboratedWidths":
        """Parse `paths` under one source manager, elaborate them together and record every expression."""
        source_manager = sl.SourceManager()
        for directory in include_dirs or []:
            if Path(directory).is_dir():
                source_manager.addUserDirectories(directory)
        bag = _options_bag(defines)
        trees = [sl.SyntaxTree.fromFile(str(path), source_manager, options=bag) for path in paths]
        return cls.build_from_trees(trees, bag)

    @classmethod
    def build_from_trees(
        cls, trees: list, bag: "sl.Bag", with_connections: bool = True, only_path: str | Path | None = None
    ) -> "ElaboratedWidths":
        """Elaborate trees that share one source manager and record every expression. A tree may be added to
        several compilations, so a package parsed once serves every file compiled against it. With `only_path`
        only the expressions of that file are recorded."""
        record = cls()
        record._only_path = _normal_path(only_path) if only_path is not None else None
        compilation = sl.Compilation(bag)
        for tree in trees:
            compilation.addSyntaxTree(tree)
            record.file_count += 1
        record.error_count = sum(1 for d in compilation.getAllDiagnostics() if d.isError())
        manager = compilation.sourceManager
        record._walk(compilation.getRoot(), manager)
        if with_connections:
            for top in compilation.getRoot().topInstances:
                record._add_connections(top)
        return record

    def _walk(self, root: object, manager: sl.SourceManager) -> None:
        """Record every expression, one instance body at a time. A single visit of the whole root descends through
        every nested instance, so an endless hierarchy (slang stops it at its instance depth limit) exhausts the
        native stack; here a visit stops at the next instance body, which is queued with its depth. An instance's
        own expressions (its port connections) are visited with the instance that holds it."""
        pending: list[tuple[object, int]] = []

        def callback(depth: int, own_body: bool):
            first = [own_body]  # a body visit begins at the body itself, which is not queued again

            def visit(node: object) -> object:
                if isinstance(node, sl.Symbol) and node.kind == sl.SymbolKind.InstanceBody:
                    if first[0]:
                        first[0] = False
                        return None
                    pending.append((node, depth + 1))
                    return sl.VisitAction.Skip
                return self._visit(node, manager)

            return visit

        root.visit(callback(-1, False))
        seen: set[tuple] = set()
        walked: dict[tuple, int] = {}  # module -> distinct parameter assignments walked
        cache: dict[tuple[int, int], frozenset[str]] = {}
        while pending:
            body, depth = pending.pop()
            if depth >= _MAX_INSTANCE_DEPTH:
                continue  # slang reports the endless hierarchy; below this depth nothing is elaborated
            if not _first_of_its_kind(seen, body, cache):
                continue  # the same module with the same width-affecting parameters records the same expressions again
            module = _body_key(body, cache)[:3]
            if walked.get(module, 0) >= _MAX_BODIES_PER_MODULE:
                location = body.definition.location
                self.limited_modules.add(
                    (body.definition.name, self._path_of(location, manager), manager.getLineNumber(location), manager.getColumnNumber(location))
                )
                continue  # a tree whose every path has other parameters has no end; its bodies are not walked further
            walked[module] = walked.get(module, 0) + 1
            body.visit(callback(depth, True))

    def _add_connections(self, top: object) -> None:
        """Record every port connection of the instances under `top`, keyed by the module that instantiates
        them, so a connection is found without a source position."""
        cache: dict[tuple[int, int], frozenset[str]] = {}
        pending = [(top.body, top.definition.name, 0)]
        seen: set[tuple] = {_body_key(top.body, cache)}
        walked: dict[str, int] = {}  # module name -> scopes walked
        while pending:
            scope, parent_module, depth = pending.pop()
            if depth >= _MAX_INSTANCE_DEPTH:
                continue  # slang stops an endless hierarchy at this depth and reports it; below it nothing is elaborated
            if walked.get(parent_module, 0) >= _MAX_BODIES_PER_MODULE:
                continue  # the walk of the widths reports the module
            walked[parent_module] = walked.get(parent_module, 0) + 1
            for member in scope:
                kind = member.kind
                if kind == sl.SymbolKind.Instance:
                    self._add_instance(member, parent_module, member.name)
                    if _first_of_its_kind(seen, member.body, cache):
                        pending.append((member.body, member.definition.name, depth + 1))
                elif kind == sl.SymbolKind.InstanceArray:
                    for element in member:
                        self._add_instance(element, parent_module, member.name)
                        if _first_of_its_kind(seen, element.body, cache):
                            pending.append((element.body, element.definition.name, depth + 1))
                elif kind in (sl.SymbolKind.GenerateBlock, sl.SymbolKind.GenerateBlockArray):
                    pending.append((member, parent_module, depth))

    def _add_instance(self, instance: object, parent_module: str, name: str) -> None:
        for connection in instance.portConnections:
            if connection.port.kind == sl.SymbolKind.InterfacePort:
                continue  # an interface port connects an interface, which has no data type to compare
            port_type = connection.port.type
            if not port_type.isIntegral:
                continue
            expression_width = _connected_width(connection.expression)
            key = (parent_module, name, connection.port.name)
            self._connections.setdefault(key, set()).add((port_type.bitWidth, expression_width))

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
        key = (span, node.kind == sl.ExpressionKind.NamedValue)
        if key[1]:
            origin = _origin_of(node.symbol)
            if origin is not None:
                self._origins[key] = origin
        self._widths.setdefault(key, set()).add(node_type.bitWidth)
        self._signed.setdefault(key, set()).add(bool(node_type.isSigned))

    def widths_at(self, path: str | Path, start: int, end: int) -> ElaboratedWidth | None:
        span = (_normal_path(path), start, end)
        # A name inside a member access or select reports the range of the whole access, so a
        # non-name node on the same span is the expression itself and wins over the name.
        key = (span, False) if (span, False) in self._widths else (span, True)
        widths = self._widths.get(key)
        if widths is None:
            return None
        return ElaboratedWidth(frozenset(widths), frozenset(self._signed[key]), self._origins.get(key))

    def connection_widths(self, parent_module: str | None, instance: str | None, port: str | None) -> frozenset[tuple[int, int | None]]:
        """`(port width, connected expression width)` of the connection in each elaborated instance, or an
        empty set when slang elaborated no instance of that name in that module."""
        if not (parent_module and instance and port):
            return frozenset()
        return frozenset(self._connections.get((parent_module, instance, port), ()))

    def widths_for(self, node: object, tree: object) -> ElaboratedWidth | None:
        """The widths of a syntax node of `tree`, read from the span of the node, or None when slang has no entry."""
        span = getattr(node, "sourceRange", None)
        manager = getattr(tree, "sourceManager", None)
        if span is None or manager is None or span.start == sl.SourceLocation.NoLocation:
            return None
        return self.widths_at(manager.getFileName(span.start), span.start.offset, span.end.offset)

    def is_macro_expansion(self, node: object, tree: object) -> bool:
        """The node was produced by a macro expansion, so its span names no text of its own file."""
        span = getattr(node, "sourceRange", None)
        manager = getattr(tree, "sourceManager", None)
        if span is None or manager is None:
            return False
        return bool(manager.isMacroLoc(span.start) or manager.isMacroLoc(span.end))

    def __len__(self) -> int:
        return len({span for span, _is_name in self._widths})

    def limit_diagnostics(self, file_name: str | Path) -> list[dict]:
        """A warning for each module declared in `file_name` that has more distinct parameter assignments than the
        walk covered. The widths recorded for its expressions come from the assignments walked."""
        path = _normal_path(file_name)
        return [
            {
                "code": ELABORATION_LIMIT_CODE,
                "message": (
                    f"Module '{name}' has more than {_MAX_BODIES_PER_MODULE} distinct parameter assignments; the widths "
                    "recorded inside it come from the first assignments walked and may be incomplete"
                ),
                "file": str(file_name),
                "line": line,
                "col": column,
                "severity": "warning",
                "category": "syntax_and_structure",
            }
            for name, module_path, line, column in sorted(self.limited_modules)
            if module_path == path
        ]

    def to_payload(self) -> dict:
        """The record as plain data, for the elaboration cache. Paths are listed once and spans refer to them."""
        files: dict[str, int] = {}
        spans = []
        for (span, is_name), widths in self._widths.items():
            path, start, end = span
            index = files.setdefault(path, len(files))
            signed = sorted(int(flag) for flag in self._signed[(span, is_name)])
            origin = self._origins.get((span, is_name))
            spans.append([index, start, end, int(is_name), sorted(widths), signed, origin.value if origin else ""])
        connections = [
            [parent, instance, port, sorted(([port_width, expr_width] for port_width, expr_width in pairs), key=_pair_order)]
            for (parent, instance, port), pairs in self._connections.items()
        ]
        return {
            "layout": _PAYLOAD_LAYOUT,
            "files": list(files),
            "spans": spans,
            "port_width_pairs": connections,
            "file_count": self.file_count,
            "error_count": self.error_count,
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "ElaboratedWidths":
        """Rebuild a record from `to_payload` data. Raises ValueError for data of another layout or shape."""
        if payload.get("layout") != _PAYLOAD_LAYOUT:
            raise ValueError("elaboration cache payload has another layout")
        record = cls()
        try:
            files = [str(path) for path in payload["files"]]
            for index, start, end, is_name, widths, signed, origin in payload["spans"]:
                key = ((files[index], int(start), int(end)), bool(is_name))
                record._widths[key] = {int(width) for width in widths}
                record._signed[key] = {bool(flag) for flag in signed}
                if origin:
                    record._origins[key] = TypeOrigin(origin)
            for parent, instance, port, pairs in payload["port_width_pairs"]:
                record._connections[(str(parent), str(instance), str(port))] = {
                    (int(port_width), None if expr_width is None else int(expr_width)) for port_width, expr_width in pairs
                }
            record.file_count = int(payload["file_count"])
            record.error_count = int(payload["error_count"])
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise ValueError(f"elaboration cache payload is malformed: {error}") from error
        return record
