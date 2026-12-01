from ..syntax_kinds import (
    ASSIGNMENT_PATTERN_ITEM_KIND,
    DOT_TOKEN_KIND,
    DOUBLE_COLON_TOKEN_KIND,
    IDENTIFIER_NAME_KIND,
    IDENTIFIER_SELECT_NAME_KIND,
    PACKAGE_DECLARATION_KIND,
    PACKAGE_IMPORT_DECLARATION_KIND,
    ROOT_SCOPE_KIND,
    SCOPED_NAME_KIND,
    STAR_TOKEN_KIND,
)
from ..traversal.visited_once import VisitedOnce
from .shared import identifier_name


def is_member_selector(raw: object) -> bool:
    """The right side of a dot selects a member, not a lexical-scope symbol."""
    parent = getattr(raw, "parent", None)
    if getattr(parent, "kind", None) == ASSIGNMENT_PATTERN_ITEM_KIND:
        return getattr(parent, "key", None) is raw
    return (getattr(parent, "kind", None) == SCOPED_NAME_KIND
            and getattr(getattr(parent, "separator", None), "kind", None) == DOT_TOKEN_KIND
            and getattr(parent, "right", None) is raw)


def is_hierarchical_path_base(raw: object) -> bool:
    """The first segment of a `.`-joined path (`g_blk` in `g_blk.t`).

    The segment may be a variable, an instance, a generate-block label or a name this file cannot see.
    """
    parent = getattr(raw, "parent", None)
    return (getattr(parent, "kind", None) == SCOPED_NAME_KIND
            and getattr(getattr(parent, "separator", None), "kind", None) == DOT_TOKEN_KIND
            and getattr(parent, "left", None) is raw)


def member_selector_base_name(raw: object) -> str | None:
    """For the member in `base.member`, the name of a plain identifier `base`."""
    if not is_member_selector(raw):
        return None
    left = getattr(getattr(raw, "parent", None), "left", None)
    if getattr(left, "kind", None) != IDENTIFIER_NAME_KIND:
        return None
    return identifier_name(left)


ROOT_PATH_SEGMENT = "$root"


def hierarchical_path_prefix(raw: object) -> list[str] | None:
    """For the member in `a.b[1].member`, the segment names before it (`["a", "b"]`; an index is dropped).

    `$root` is returned as `ROOT_PATH_SEGMENT`. None when `raw` is not the right side of a `.`-joined
    path, or when a segment is not a plain name (a call, a cast, a package scope).
    """
    parent = getattr(raw, "parent", None)
    if not (getattr(parent, "kind", None) == SCOPED_NAME_KIND
            and getattr(getattr(parent, "separator", None), "kind", None) == DOT_TOKEN_KIND
            and getattr(parent, "right", None) is raw):
        return None
    return _path_segments(getattr(parent, "left", None))


def _path_segments(node: object) -> list[str] | None:
    """Segment names of a `.`-joined path, left to right, read by walking down the left side."""
    names: list[str] = []
    seen = VisitedOnce()
    while seen.first_time(node):
        if getattr(node, "kind", None) != SCOPED_NAME_KIND:
            first = _path_segment_name(node)
            if first is None:
                return None
            names.append(first)
            names.reverse()
            return names
        if getattr(getattr(node, "separator", None), "kind", None) != DOT_TOKEN_KIND:
            return None
        last = _path_segment_name(getattr(node, "right", None))
        if last is None:
            return None
        names.append(last)
        node = getattr(node, "left", None)
    return None


def _path_segment_name(node: object) -> str | None:
    kind = getattr(node, "kind", None)
    if kind == ROOT_SCOPE_KIND:
        return ROOT_PATH_SEGMENT
    if kind in (IDENTIFIER_NAME_KIND, IDENTIFIER_SELECT_NAME_KIND):
        return identifier_name(node)
    return None


def _is_double_colon_scoped_name(node: object) -> bool:
    """True if `node` is a `ScopedNameSyntax` joined by `::`, not `.`.

    pyslang represents BOTH `pkg::name` package scope resolution AND
    `struct_var.field` member access with the same `ScopedNameSyntax` node --
    syntactically identical before elaboration can tell a namespace path from a
    struct/interface member path -- distinguished only by `.separator.kind`.
    Every predicate in this module must check this, or it will misfire on
    ordinary `var.field` member access (confirmed directly: `perms.U0` on a
    `perms_t` struct variable parses to a `ScopedNameSyntax` exactly like
    `pkg::name`, separator token `.` vs `::`).
    """
    if getattr(node, "kind", None) != SCOPED_NAME_KIND:
        return False
    separator = getattr(node, "separator", None)
    return getattr(separator, "kind", None) == DOUBLE_COLON_TOKEN_KIND


def is_scoped_name_qualifier(raw: object) -> bool:
    """True if `raw` is the left (namespace-qualifier) segment of a `pkg::name`
    scoped-name expression (`pkg::name`, `pkg::sub::name`, ...) -- never of the
    `.`-joined `var.field` member-access shape that shares the same node kind.

    The qualifier segment names a package/class scope, not a variable, so it must
    never be treated as an ordinary identifier reference (which would otherwise
    register it as an implicit net) -- unlike the other structural-name predicates
    in `structural_name_predicates.py`, this applies unconditionally to every
    `::`-joined scope-resolution qualifier, regardless of what the whole scoped
    name resolves to.
    """
    parent = getattr(raw, "parent", None)
    return _is_double_colon_scoped_name(parent) and getattr(parent, "left", None) is raw


def scoped_name_package_qualifier(raw: object) -> str | None:
    """If `raw` is the terminal (rightmost) identifier of a simple two-segment
    `pkg::name` scoped-name expression, return `"pkg"`; otherwise `None`.

    Deliberately narrow to the two-segment `::`-joined shape
    (`ScopedNameSyntax.left` a plain identifier, not itself a nested
    `ScopedNameSyntax`, and joined by `::` rather than `.` -- see
    `_is_double_colon_scoped_name`) -- this is the dominant shape
    for package-qualified references, and a deeper chain (`a::b::c`,
    e.g. nested class scope resolution) is deliberately left unresolved rather
    than guessed at.
    """
    parent = getattr(raw, "parent", None)
    if not _is_double_colon_scoped_name(parent) or getattr(parent, "right", None) is not raw:
        return None
    left = getattr(parent, "left", None)
    if getattr(left, "kind", None) == SCOPED_NAME_KIND:
        return None
    return identifier_name(left)


def package_import_items(raw: object) -> list[tuple[str, str | None]]:
    """Extract `(package_name, imported_name)` pairs from a
    `PackageImportDeclarationSyntax` (`import pkg::*;` / `import pkg::NAME;`).

    `imported_name` is `None` for the wildcard form. `.package`/`.item` are bare
    tokens, not `IdentifierNameSyntax` nodes, so `IdentifierNameHandler` never
    visits them -- this is the only place that reads them.
    """
    if getattr(raw, "kind", None) != PACKAGE_IMPORT_DECLARATION_KIND:
        return []
    items: list[tuple[str, str | None]] = []
    for item in getattr(raw, "items", None) or []:
        package_token = getattr(item, "package", None)
        package_name = getattr(package_token, "valueText", None)
        if not package_name:
            continue
        item_token = getattr(item, "item", None)
        if getattr(item_token, "kind", None) == STAR_TOKEN_KIND:
            items.append((package_name, None))
            continue
        item_name = getattr(item_token, "valueText", None)
        if item_name:
            items.append((package_name, item_name))
    return items


def tree_has_package_declaration(tree: object) -> bool:
    """True if the syntax tree's compilation unit contains at least one package declaration."""
    root = getattr(tree, "root", None)
    members = getattr(root, "members", None)
    if not members:
        return False
    return any(getattr(m, "kind", None) == PACKAGE_DECLARATION_KIND for m in members)
