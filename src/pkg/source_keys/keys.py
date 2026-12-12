"""Keys that name a piece of source text the same way in a syntax tree and in a compilation of it.

A piece of text outside any macro is named by its file and its start and end offsets. Text written by a macro has no
position of its own: each expansion is a fresh buffer, so an offset inside it differs between compilations. Such text is
named by where it came from instead. Its call site is the outermost macro use in the user's file, and its origin is the
place its tokens were written (the macro body, or the argument as the user wrote it, however deeply the macros nest).
The call site tells two uses of one macro apart. Neither number depends on a buffer, so a syntax tree and a compilation
of the same files give the same key.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pyslang as sl

@lru_cache(maxsize=8192)
def _normal_text(path: str) -> str:
    # realpath, so one file has one name however it was reached (a link, a path relative to the working directory)
    return os.path.normcase(os.path.realpath(path))


def normal_path(path: str | Path) -> str:
    """The one name of a source file, however it was reached."""
    return _normal_text(str(path))


@dataclass(frozen=True)
class SourceKey:
    """The key of a piece of source text. `call_site` is None for text that no macro wrote."""

    path: str
    start: int
    end: int
    call_site: tuple[str, int] | None = None


@dataclass(frozen=True)
class SourcePosition:
    """Where a construct is, for a site: the file, line, column and offset of its first character. For text that a macro
    wrote this is the macro use in the user's file, and `origin` is the file and the start and end offsets where the text
    was written (`SourceKey.path`, `start`, `end`), so two constructs that one macro use writes have different positions
    when any of their text differs. Constructs made of the same tokens (a macro that writes its argument twice) have the
    same position, and are judged alike."""

    path: str
    line: int
    column: int
    offset: int
    origin: tuple[str, int, int, int] | None = None
    expansion: tuple[str, str, int, int] | None = None  # the macro, and the file, line and column of its body text


@dataclass(frozen=True)
class ModuleKey:
    """The identity of a module declaration: its name and the key of the name as written."""

    name: str
    key: SourceKey


def _call_site(manager: sl.SourceManager, location: sl.SourceLocation) -> sl.SourceLocation:
    """The macro use in a file that the text at `location` comes from. Each step goes to the use that wrote the macro, so
    the walk ends at the first location that is in a file."""
    while manager.isMacroLoc(location):
        location = manager.getExpansionLoc(location)
    return location


def _origin(manager: sl.SourceManager, location: sl.SourceLocation) -> sl.SourceLocation:
    """The place in a file where the text at `location` was first written. Each step goes to where the token before the
    expansion was written, so the walk ends at the first location that is in a file."""
    while manager.isMacroLoc(location):
        location = manager.getOriginalLoc(location)
    return location


def source_key(manager: sl.SourceManager, source_range: sl.SourceRange) -> SourceKey | None:
    """The key of the text in `source_range`, or None when it has none: no location, a start and an end written by
    different macro uses or in different files."""
    start, end = source_range.start, source_range.end
    if start == sl.SourceLocation.NoLocation or end == sl.SourceLocation.NoLocation:
        return None
    if not manager.isMacroLoc(start) and not manager.isMacroLoc(end):
        path = normal_path(manager.getFileName(start))
        if normal_path(manager.getFileName(end)) != path:
            return None
        return SourceKey(path, start.offset, end.offset)
    start_call, end_call = _call_site(manager, start), _call_site(manager, end)
    start_origin, end_origin = _origin(manager, start), _origin(manager, end)
    call_path = normal_path(manager.getFileName(start_call))
    origin_path = normal_path(manager.getFileName(start_origin))
    if (
        start_call.offset != end_call.offset
        or normal_path(manager.getFileName(end_call)) != call_path
        or normal_path(manager.getFileName(end_origin)) != origin_path
    ):
        return None
    return SourceKey(origin_path, start_origin.offset, end_origin.offset, (call_path, start_call.offset))


def node_position(manager: sl.SourceManager, node: object, anchor: sl.SourceLocation | None = None) -> SourcePosition | None:
    """The position of the first character of a syntax node (see `source_position`), so a collector of sites reads the
    node's range here and not itself."""
    return source_position(manager, node.sourceRange, anchor)


def source_position(
    manager: sl.SourceManager, source_range: sl.SourceRange, anchor: sl.SourceLocation | None = None
) -> SourcePosition | None:
    """The position of the first character of `source_range`, or None when it has none.

    For text a macro wrote, `origin` is where the text was written: the range (or its start when the start and end were
    written apart), and the place where the macro body wrote `anchor` (a token that tells the construct from the others
    one macro use writes, such as an assignment's operator). Two constructs written from the same text have one origin."""
    start = source_range.start
    if start == sl.SourceLocation.NoLocation:
        return None
    call = _call_site(manager, start)
    origin = None
    expansion = None
    if manager.isMacroLoc(start):
        placed = anchor if anchor is not None and manager.isMacroLoc(anchor) else start
        body = manager.getOriginalLoc(placed)
        expansion = (
            str(manager.getMacroName(placed)),
            normal_path(manager.getFileName(body)),
            manager.getLineNumber(body),
            manager.getColumnNumber(body),
        )
        key = source_key(manager, source_range)
        if key is not None:
            path, first, last = key.path, key.start, key.end
        else:
            written = _origin(manager, start)
            path, first, last = normal_path(manager.getFileName(written)), written.offset, written.offset
        anchored = first if anchor is None else _origin(manager, anchor).offset
        origin = (path, first, last, anchored)
    return SourcePosition(
        normal_path(manager.getFileName(call)),
        manager.getLineNumber(call),
        manager.getColumnNumber(call),
        call.offset,
        origin,
        expansion,
    )


def joined_range(first: object, last: object) -> sl.SourceRange:
    """The source range from the start of the syntax node `first` to the end of the syntax node `last`."""
    return sl.SourceRange(first.sourceRange.start, last.sourceRange.end)


def operator_anchor(node: object) -> sl.SourceLocation | None:
    """The location of the operator token of a binary expression (an assignment, a comparison), the token that tells it
    from the other expressions one macro use writes; None when it has none."""
    token = getattr(node, "operatorToken", None)
    return None if token is None else token.location


def assignment_anchor(node: object) -> sl.SourceLocation | None:
    """The location of the `=` or `<=` or `op=` token of an assignment node (an assignment expression, or a declarator
    with an initializer), the token that tells it from the other assignments one macro use writes; None when it has none."""
    token = getattr(node, "operatorToken", None)
    if token is None:
        initializer = getattr(node, "initializer", None)
        token = getattr(initializer, "equals", None)
    return None if token is None else token.location


def module_key(manager: sl.SourceManager, declaration: object) -> ModuleKey | None:
    """The identity of the module, interface or program that `declaration` (its syntax node) declares, or None when its
    name has no key."""
    name = declaration.header.name
    key = source_key(manager, name.range)
    return None if key is None else ModuleKey(name.valueText, key)
