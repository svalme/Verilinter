"""Read-only bit-width and port-connection record for an elaborated file set.

The record is keyed by the source span of an expression. A span visited under several instances of one module
(parameter overrides differ) keeps every width it had, so a reader can tell a single answer from a disagreement.
Slang compilation and walking live in `width_walker.py`, cache serialization in `width_payload.py`, and
body-cap warning formatting in `limit_diagnostics.py`."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import os
from pathlib import Path

import pyslang as sl

from .limit_effects import LimitEffects
from .module_combos import ModuleCombosRecord
from .type_origin import TypeOrigin

SpanKey = tuple[str, int, int]


@lru_cache(maxsize=8192)
def _normal_text(path: str) -> str:
    # realpath, so one file has one name however it was reached (a link, a path relative to the working directory);
    # cached because the question is asked for every expression
    return os.path.normcase(os.path.realpath(path))


def _normal_path(path: str | Path) -> str:
    return _normal_text(str(path))


DeclarationKey = tuple[str, int, int]  # path, line and column of a declarator


@dataclass(frozen=True)
class ElaboratedArraySizes:
    """The unpacked dimension sizes (outermost first) a declaration had in each elaborated instance. `limited` is True
    when the declared dimensions name a parameter and the body cap left the module's bodies partly unwalked."""

    sizes: frozenset[tuple[int, ...]]
    limited: bool

    @property
    def single(self) -> tuple[int, ...] | None:
        """The sizes when every instance agrees, else None."""
        return next(iter(self.sizes)) if len(self.sizes) == 1 and not self.limited else None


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
    """Read-only query record of elaborated expression widths, port-connection widths, and walk limits."""

    def __init__(self) -> None:
        self._widths: dict[tuple[SpanKey, bool], set[int]] = {}
        self._signed: dict[tuple[SpanKey, bool], set[bool]] = {}
        self._origins: dict[tuple[SpanKey, bool], TypeOrigin] = {}
        # (parent module, instance name, port name) -> (port width, connected expression width) of each elaborated instance
        self._connections: dict[tuple[str, str, str], set[tuple[int, int | None]]] = {}
        # declarator -> (source offset, whether the written dimensions name anything, the dimension sizes of each instance)
        self._arrays: dict[DeclarationKey, tuple[int, bool, set[tuple[int, ...]]]] = {}
        self.file_count = 0
        self.error_count = 0
        # modules with more distinct parameter assignments than the walk covered: (name, path, line, column) of the declaration
        self.limited_modules: set[tuple[str, str, int, int]] = set()
        # the definitions whose recorded widths that cap left incomplete (the capped ones and those below them that take
        # their parameter values from them), and which expressions among them cannot depend on a parameter
        self.limit_effects = LimitEffects()
        # the expressions of each module under each parameter combination, when the walk was asked to record them
        self.combos: ModuleCombosRecord | None = None

    def connections_only(self) -> "ElaboratedWidths":
        """The record that a walk of the port connections alone makes: the same connections, counts and walk limits, and no
        expression, array size or parameter-free mark (those come from walking the expressions)."""
        kept = ElaboratedWidths()
        kept._connections = self._connections
        kept.file_count = self.file_count
        kept.error_count = self.error_count
        kept.limited_modules = self.limited_modules
        kept.limit_effects = self.limit_effects.without_parameter_free()
        return kept

    def add_expression(
        self,
        key: tuple[SpanKey, bool],
        bit_width: int,
        is_signed: bool,
        origin: TypeOrigin | None = None,
    ) -> None:
        if origin is not None:
            self._origins[key] = origin
        self._widths.setdefault(key, set()).add(bit_width)
        self._signed.setdefault(key, set()).add(is_signed)

    def add_connection(
        self,
        parent_module: str,
        instance: str,
        port: str,
        port_width: int,
        expression_width: int | None,
    ) -> None:
        key = (parent_module, instance, port)
        self._connections.setdefault(key, set()).add((port_width, expression_width))

    def add_array(self, key: DeclarationKey, offset: int, names_parameter: bool, sizes: tuple[int, ...]) -> None:
        self._arrays.setdefault(key, (offset, names_parameter, set()))[2].add(sizes)

    def array_sizes(self, location: dict | None) -> ElaboratedArraySizes | None:
        """The unpacked dimension sizes of the declaration at `location` (a symbol's declaration, with file, line and
        column), or None when the walk saw no such declaration (a generate branch the parameters switch off, a module
        no top-level module instantiates)."""
        if not location or "file" not in location:
            return None
        key = (_normal_path(location["file"]), location.get("line", 0), location.get("col", 0))
        found = self._arrays.get(key)
        if found is None:
            return None
        offset, names_parameter, sizes = found
        limited = names_parameter and self.limit_effects.encloses((key[0], offset, offset))
        return ElaboratedArraySizes(frozenset(sizes), limited)

    def add_limited_module(self, name: str, path: str, line: int, column: int) -> None:
        self.limited_modules.add((name, path, line, column))

    def widths_at(self, path: str | Path, start: int, end: int) -> ElaboratedWidth | None:
        span = (_normal_path(path), start, end)
        # A name inside a member access or select reports the range of the whole access, so a
        # non-name node on the same span is the expression itself and wins over the name.
        key = (span, False) if (span, False) in self._widths else (span, True)
        widths = self._widths.get(key)
        if widths is None:
            return None
        return ElaboratedWidth(frozenset(widths), frozenset(self._signed[key]), self._origins.get(key))

    def connection_widths(
        self, parent_module: str | None, instance: str | None, port: str | None
    ) -> frozenset[tuple[int, int | None]]:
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

    def is_limit_affected(self, node: object, tree: object) -> bool:
        """The widths the record holds for this syntax node may be incomplete: it lies in a definition the body cap left
        partly unwalked (or one that takes parameter values from it), and its width can depend on a parameter."""
        if not self.limit_effects:
            return False
        span = getattr(node, "sourceRange", None)
        manager = getattr(tree, "sourceManager", None)
        if span is None or manager is None or span.start == sl.SourceLocation.NoLocation:
            return False
        key_span = (_normal_path(manager.getFileName(span.start)), span.start.offset, span.end.offset)
        key = (key_span, False) if (key_span, False) in self._widths else (key_span, True)
        return self.limit_effects.affects_expression(key, key_span)

    def connection_is_limit_affected(self, parent_module: str | None) -> bool:
        """A connection inside `parent_module` was established, in part, by walk work the body cap skipped."""
        return self.limit_effects.affects_module(parent_module)

    def is_macro_expansion(self, node: object, tree: object) -> bool:
        """The node was produced by a macro expansion, so its span names no text of its own file."""
        span = getattr(node, "sourceRange", None)
        manager = getattr(tree, "sourceManager", None)
        if span is None or manager is None:
            return False
        return bool(manager.isMacroLoc(span.start) or manager.isMacroLoc(span.end))

    def __len__(self) -> int:
        return len({span for span, _is_name in self._widths})
