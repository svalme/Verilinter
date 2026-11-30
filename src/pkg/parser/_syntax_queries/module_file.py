from pathlib import PurePath

from ..syntax_kinds import (
    COMPILATION_UNIT_KIND,
    MODULE_DECLARATION_KIND,
    TIME_UNITS_DECLARATION_KIND,
    TIMESCALE_DIRECTIVE_KIND,
)
from ..types import SyntaxTree


def module_declaration_name(raw: object) -> str | None:
    header = getattr(raw, "header", None)
    name = getattr(header, "name", None)
    value = getattr(name, "value", None)
    return value if isinstance(value, str) and value else None


def module_declaration_names_in_file(tree: SyntaxTree) -> list[str]:
    from ..syntax_queries import is_module_declaration_node

    root = tree.root
    names: list[str] = []
    if getattr(root, "kind", None) == COMPILATION_UNIT_KIND:
        for member in getattr(root, "members", None) or []:
            if getattr(member, "kind", None) != MODULE_DECLARATION_KIND:
                continue
            name = module_declaration_name(member)
            if name:
                names.append(name)
        return names
    if is_module_declaration_node(root):
        name = module_declaration_name(root)
        if name:
            names.append(name)
    return names


def module_declaration_file_stem(current_file: str | None) -> str | None:
    if not current_file:
        return None
    return PurePath(current_file).stem


def is_module_filename_mismatch(raw: object, tree: SyntaxTree, current_file: str | None) -> bool:
    from ..syntax_queries import is_first_module_declaration_in_file

    if not is_first_module_declaration_in_file(raw, tree):
        return False
    stem = module_declaration_file_stem(current_file)
    if not stem:
        return False
    return stem not in module_declaration_names_in_file(tree)


def primitive_declaration_name(raw: object) -> str | None:
    name = getattr(raw, "name", None)
    value = getattr(name, "value", None)
    return value if isinstance(value, str) and value else None


def is_module_declaration_node(raw: object) -> bool:
    return getattr(raw, "kind", None) == MODULE_DECLARATION_KIND


def is_first_module_declaration_in_file(raw: object, tree: SyntaxTree) -> bool:
    if not is_module_declaration_node(raw):
        return False
    root = tree.root
    if getattr(root, "kind", None) == COMPILATION_UNIT_KIND:
        members = getattr(root, "members", None)
        if members is None:
            return False
        for member in members:
            if getattr(member, "kind", None) == MODULE_DECLARATION_KIND:
                return member is raw
        return False
    return root is raw


_FIRST_MODULE_MEMO: list[object] = [None, None]  # the tree last asked about and its first module declaration


def _first_module_declaration(tree: SyntaxTree) -> object | None:
    """The first module declaration among the members of the file's root, found once per tree: the question is asked
    for every module of the file, so a scan per question would grow with the square of the module count."""
    if _FIRST_MODULE_MEMO[0] is tree:
        return _FIRST_MODULE_MEMO[1]
    first = None
    for member in getattr(tree.root, "members", None) or []:
        if getattr(member, "kind", None) == MODULE_DECLARATION_KIND:
            first = member
            break
    _FIRST_MODULE_MEMO[0], _FIRST_MODULE_MEMO[1] = tree, first
    return first


def is_extra_module_declaration_in_file(raw: object, tree: SyntaxTree) -> bool:
    if not is_module_declaration_node(raw):
        return False
    if getattr(tree.root, "kind", None) != COMPILATION_UNIT_KIND:
        return False
    if getattr(getattr(raw, "parent", None), "kind", None) != COMPILATION_UNIT_KIND:
        return False  # a module declared inside another module is not a member of the file
    first = _first_module_declaration(tree)
    return first is not None and raw is not first


def _has_timescale_in_trivia(tok: object) -> bool:
    if tok is None:
        return False
    trivia_list = getattr(tok, "trivia", None)
    if not trivia_list:
        return False
    for tr in trivia_list:
        syn = getattr(tr, "syntax", None)
        if callable(syn):
            syn = syn()
        if getattr(syn, "kind", None) == TIMESCALE_DIRECTIVE_KIND:
            return True
    return False


def has_timescale_directive_before(raw: object, tree: SyntaxTree) -> bool:
    if tree is None:
        return False
    root = getattr(tree, "root", None)
    if root is None:
        return False

    first_tok = getattr(root, "getFirstToken", lambda: None)()
    if _has_timescale_in_trivia(first_tok):
        return True

    if getattr(root, "kind", None) == COMPILATION_UNIT_KIND:
        for member in getattr(root, "members", None) or []:
            mem_tok = getattr(member, "getFirstToken", lambda: None)()
            if _has_timescale_in_trivia(mem_tok):
                return True
            if member is raw:
                break

    raw_tok = getattr(raw, "getFirstToken", lambda: None)()
    if _has_timescale_in_trivia(raw_tok):
        return True

    return False


def _declares_time_unit(member: object) -> bool:
    keyword = getattr(member, "keyword", None)
    return getattr(member, "kind", None) == TIME_UNITS_DECLARATION_KIND and getattr(keyword, "valueText", "") == "timeunit"


def has_time_unit_declaration(raw: object, tree: SyntaxTree) -> bool:
    """True when the module states its time unit with a `timeunit` declaration, in the module or in the compilation
    unit before it. The standard counts that as specifying a time unit, like a `timescale directive."""
    if any(_declares_time_unit(member) for member in getattr(raw, "members", None) or []):
        return True
    root = getattr(tree, "root", None)
    if getattr(root, "kind", None) != COMPILATION_UNIT_KIND:
        return False
    for member in getattr(root, "members", None) or []:
        if member is raw:
            return False
        if _declares_time_unit(member):
            return True
    return False


def is_missing_timescale_directive(raw: object, tree: SyntaxTree) -> bool:
    return (
        is_first_module_declaration_in_file(raw, tree)
        and not has_timescale_directive_before(raw, tree)
        and not has_time_unit_declaration(raw, tree)
    )
