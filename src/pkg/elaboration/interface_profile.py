"""What a file offers the rest of the set, read from its syntax: the part of it that body edits do not touch.

A module's widths depend on its parameters, on the modules it instantiates and on the generate structure around its
instances. They do not depend on the bodies of its procedural blocks, continuous assignments and variable or net
declarations. The fingerprint hashes everything except those bodies, so a file whose fingerprint is unchanged still has
the same instances and the same parameter values flowing to its children. A file that holds anything but module
declarations (a package, an interface, a class, a function or type at file level) is not eligible: another file may
depend on it, so an edit to it is never treated as a body edit.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import pyslang as sl

MAX_SYNTAX_DEPTH = 400
"""How deeply the syntax of a file may nest for its profile to be read."""

_BODY_KINDS = frozenset(
    {
        sl.SyntaxKind.ContinuousAssign,
        sl.SyntaxKind.AlwaysBlock,
        sl.SyntaxKind.AlwaysCombBlock,
        sl.SyntaxKind.AlwaysFFBlock,
        sl.SyntaxKind.AlwaysLatchBlock,
        sl.SyntaxKind.InitialBlock,
        sl.SyntaxKind.FinalBlock,
        sl.SyntaxKind.DataDeclaration,
        sl.SyntaxKind.NetDeclaration,
    }
)
"""Members whose text cannot change which instances exist or what parameter values reach them."""


@dataclass(frozen=True)
class FileProfile:
    eligible: bool  # the file holds module declarations and nothing else
    fingerprint: str  # hash of the file's text without the bodies above
    instantiated: tuple[str, ...]  # the module types its modules instantiate, sorted
    has_type_parameter: bool = False  # a module declares `parameter type`: its stored values are not text a replay can give


@dataclass
class _Scan:
    parts: list[str] = field(default_factory=list)
    instantiated: set[str] = field(default_factory=set)
    has_type_parameter: bool = False


def profile_of(root: object) -> FileProfile:
    """The profile of a parsed file (`SyntaxTree.root`)."""
    members = list(root.members) if root.kind == sl.SyntaxKind.CompilationUnit else [root]
    eligible = all(member.kind == sl.SyntaxKind.ModuleDeclaration for member in members)
    scan = _Scan()
    for member in members:
        if not _emit(member, scan):
            eligible = False  # nested too deeply to be read whole: an edit may hide below the limit
    digest = hashlib.sha256("".join(scan.parts).encode("utf-8")).hexdigest()
    return FileProfile(eligible, digest, tuple(sorted(scan.instantiated)), scan.has_type_parameter)


def _emit(node: object, scan: _Scan, depth: int = 0) -> bool:
    """Add the tokens of `node` to the scan except those of body members, and note the types of the instantiations and
    any type parameter. False when the syntax is nested deeper than the limit."""
    if depth >= MAX_SYNTAX_DEPTH:
        return False
    if node.kind in _BODY_KINDS:
        return True
    if node.kind == sl.SyntaxKind.HierarchyInstantiation:
        scan.instantiated.add(node.type.rawText)
    elif node.kind == sl.SyntaxKind.TypeParameterDeclaration:
        scan.has_type_parameter = True
    complete = True
    for index in range(len(node)):
        child = node[index]
        if child is None:
            continue
        if isinstance(child, sl.Token):
            scan.parts.append(child.rawText)
        elif not _emit(child, scan, depth + 1):
            complete = False
    return complete
