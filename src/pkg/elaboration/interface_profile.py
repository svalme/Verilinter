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
from enum import StrEnum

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


_INTERFACE_KINDS = frozenset({sl.SyntaxKind.ModuleHeader, sl.SyntaxKind.PortDeclaration})
"""The members that make up what a module offers its callers: the header (name, parameter list, ANSI ports) and the port
declarations of a non-ANSI header. An item of the body cannot appear in a header, so a body item cannot change a port or a
parameter default."""


class EditKind(StrEnum):
    """What an edit to a plain module file changed, from the two hashes of its profile."""

    BODY = "body"  # nothing but the bodies of procedural blocks, continuous assignments and declarations
    STRUCTURE = "structure"  # the instances, generate constructs, localparams or functions of a body: not the header
    INTERFACE = "interface"  # the header: a port, a parameter or a default (and anything that cannot be told apart)


@dataclass(frozen=True)
class FileProfile:
    eligible: bool  # the file holds module declarations and nothing else
    fingerprint: str  # hash of the file's text without the bodies above
    instantiated: tuple[str, ...]  # the module types its modules instantiate, sorted
    type_parameters: tuple[tuple[str, str], ...] = ()  # (module, parameter) of every `parameter type`
    named_parameter_types: tuple[tuple[str, str, str], ...] = ()  # (module, parameter, type name) of parameters declared with a named type
    declared: tuple[str, ...] = ()  # the modules the file declares, sorted
    imports: tuple[str, ...] = ()  # the package imports the file writes, as text: the names a parameter's type may come through
    parameters: tuple[tuple[str, str], ...] = ()  # (module, parameter) of every parameter that is not local, value or type
    interface: str = ""  # hash of the headers and non-ANSI port declarations alone: part of the fingerprint's text


@dataclass
class _Scan:
    parts: list[str] = field(default_factory=list)
    interface_parts: list[str] = field(default_factory=list)
    in_interface: int = 0  # how many interface members enclose the node being read
    instantiated: set[str] = field(default_factory=set)
    type_parameters: list[tuple[str, str]] = field(default_factory=list)
    named_parameter_types: list[tuple[str, str, str]] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)
    parameters: list[tuple[str, str]] = field(default_factory=list)
    declared: set[str] = field(default_factory=set)
    module: str = ""


def profile_of(root: object) -> FileProfile:
    """The profile of a parsed file (`SyntaxTree.root`)."""
    members = list(root.members) if root.kind == sl.SyntaxKind.CompilationUnit else [root]
    eligible = all(member.kind == sl.SyntaxKind.ModuleDeclaration for member in members)
    scan = _Scan()
    for member in members:
        if not _emit(member, scan):
            eligible = False  # nested too deeply to be read whole: an edit may hide below the limit
    digest = hashlib.sha256("".join(scan.parts).encode("utf-8")).hexdigest()
    interface = hashlib.sha256("".join(scan.interface_parts).encode("utf-8")).hexdigest()
    return FileProfile(eligible, digest, tuple(sorted(scan.instantiated)), tuple(scan.type_parameters), tuple(scan.named_parameter_types), tuple(sorted(scan.declared)), tuple(dict.fromkeys(scan.imports)), tuple(scan.parameters), interface)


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
        scan.type_parameters.extend((scan.module, str(declarator.name.valueText)) for declarator in node.declarators)
        scan.parameters.extend((scan.module, str(declarator.name.valueText)) for declarator in node.declarators)
    elif node.kind == sl.SyntaxKind.PackageImportDeclaration:
        scan.imports.append(str(node).strip())
    elif node.kind == sl.SyntaxKind.ParameterDeclaration:
        if node.keyword.kind != sl.TokenKind.LocalParamKeyword:
            scan.parameters.extend((scan.module, str(declarator.name.valueText)) for declarator in node.declarators)
        if node.type.kind == sl.SyntaxKind.NamedType:
            type_name = str(node.type).strip()
            scan.named_parameter_types.extend((scan.module, str(declarator.name.valueText), type_name) for declarator in node.declarators)
    enclosing = scan.module
    scan.in_interface += node.kind in _INTERFACE_KINDS
    if node.kind == sl.SyntaxKind.ModuleDeclaration:
        scan.module = str(node.header.name.valueText)
        scan.declared.add(scan.module)
    complete = True
    for index in range(len(node)):
        child = node[index]
        if child is None:
            continue
        if isinstance(child, sl.Token):
            scan.parts.append(child.rawText)
            if scan.in_interface:
                scan.interface_parts.append(child.rawText)
        elif not _emit(child, scan, depth + 1):
            complete = False
    scan.module = enclosing
    scan.in_interface -= node.kind in _INTERFACE_KINDS
    return complete


def edit_kind(profile: FileProfile, stored_fingerprint: object, stored_interface: object) -> EditKind:
    """What an edit changed, given the fingerprints stored before. A set stored before the interface hash was kept has none:
    an edit that changed the fingerprint is then an interface edit, which is the answer that takes the whole run."""
    if profile.fingerprint == stored_fingerprint:
        return EditKind.BODY
    if stored_interface is not None and profile.interface == stored_interface:
        return EditKind.STRUCTURE
    return EditKind.INTERFACE
