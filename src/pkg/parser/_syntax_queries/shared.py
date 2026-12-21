"""Helpers for any syntax node: its source text, location and children, a short snippet of it, the name of an identifier, and whether two expressions are the same."""
from ..types import RawNode, SyntaxNode, SyntaxTree, Token
from ..traversal.visited_once import VisitedOnce
from ..node_access import kind_of


def source_text_for_node(raw: object, tree: SyntaxTree | None) -> str | None:
    source_range = getattr(raw, "sourceRange", None)
    start = getattr(source_range, "start", None)
    end = getattr(source_range, "end", None)
    if start is None or end is None or tree is None:
        if raw is not None:
            text = str(raw).strip()
            return " ".join(text.split()) or None
        return None

    try:
        # Source offsets count bytes, so slice the encoded text: a non-ASCII character earlier in the file
        # would otherwise shift every later slice.
        source = tree.sourceManager.getSourceText(start.buffer).encode("utf-8")
        snippet = source[start.offset:end.offset].decode("utf-8", errors="replace")
        normalized = " ".join(snippet.split())
        return normalized or None
    except (UnicodeDecodeError, Exception):
        if raw is not None:
            text = str(raw).strip()
            return " ".join(text.split()) or None
        return None


def syntax_node_snippet(raw: object) -> str:
    return str(raw)


def raw_node_children(raw: object) -> list[RawNode]:
    if isinstance(raw, Token):
        return []
    try:
        return [child for child in raw if isinstance(child, (SyntaxNode, Token))]
    except TypeError:
        return []


def same_expression(first: object, second: object) -> bool:
    """True when two syntax nodes have the same shape and the same token at every leaf, so `r[i]` is the
    same reference as `r[i]` and a different one from `r[i-1]`, `r[j]` or `r`. Whitespace and comments
    do not count."""
    pending: list[tuple[object, object]] = [(first, second)]
    seen = VisitedOnce()
    while pending:
        a, b = pending.pop()
        if not seen.first_time(a):
            continue
        a_is_token, b_is_token = isinstance(a, Token), isinstance(b, Token)
        if a_is_token or b_is_token:
            if not (a_is_token and b_is_token):
                return False
            if a.kind != b.kind or a.valueText != b.valueText:
                return False
            continue
        if kind_of(a) != kind_of(b):
            return False
        a_children, b_children = raw_node_children(a), raw_node_children(b)
        if len(a_children) != len(b_children):
            return False
        pending.extend(zip(a_children, b_children))
    return True


def simple_identifier_text(expr_text: str | None) -> str | None:
    if expr_text is None:
        return None
    s = expr_text.strip()
    if s and (s[0].isalpha() or s[0] == "_") and all(c.isalnum() or c in ("_", "$") for c in s[1:]):
        return s
    return None



def _where(sm: object, position: object) -> dict[str, int | str]:
    return {
        "line": sm.getLineNumber(position),
        "col": sm.getColumnNumber(position),
        "file": str(sm.getFileName(position)),
    }


def source_position(sm: object, start: object) -> dict[str, object]:
    """Where a finding at `start` is reported, and whether the code there was written or expanded.

    Written code gives its own line, column and file. A token that came in through a macro argument is
    written at the macro use, so it gives the place it is written there. Code inside a macro body was
    written elsewhere: it is reported at the outermost macro use, with `expansion` naming the macro whose
    body holds it and the place in that body (`macro`, `file`, `line`, `col`)."""
    position = start
    seen = VisitedOnce()
    while sm.isMacroArgLoc(position) and seen.first_time(position):
        position = sm.getOriginalLoc(position)
    result: dict[str, object]
    if not sm.isMacroLoc(position):
        result = dict(_where(sm, position))
        return result
    body = sm.getOriginalLoc(position)
    expansion = {"macro": str(sm.getMacroName(position)), **_where(sm, body)}
    use = position
    seen = VisitedOnce()
    while sm.isMacroLoc(use) and seen.first_time(use):
        use = sm.getExpansionLoc(use)
    result = dict(_where(sm, use))
    result["expansion"] = expansion
    return result


def node_location(raw: object, tree: SyntaxTree | None) -> dict[str, object] | None:
    source_range = getattr(raw, "sourceRange", None)
    start = getattr(source_range, "start", None)
    if start is None or tree is None:
        return None
    sm = getattr(tree, "sourceManager", None)
    if sm is None:
        return None
    try:
        return source_position(sm, start)
    except Exception:
        return None


def token_location(raw: object, tree: SyntaxTree | None) -> dict[str, object] | None:
    loc = getattr(raw, "location", None)
    if not loc or tree is None:
        return None
    sm = getattr(tree, "sourceManager", None)
    if sm is None:
        return None
    try:
        return source_position(sm, loc)
    except Exception:
        return None


def token_raw_text(raw: object) -> str:
    text = getattr(raw, "rawText", None)
    return text if isinstance(text, str) else ""


def identifier_name(raw: object) -> str | None:
    identifier = getattr(raw, "identifier", None)
    if identifier is not None:
        value = getattr(identifier, "value", None)
        if isinstance(value, str) and value:
            return value
    value = getattr(raw, "value", None)
    if isinstance(value, str) and value:
        return value
    raw_text = getattr(raw, "rawText", None)
    if isinstance(raw_text, str) and raw_text.strip():
        return raw_text.strip()
    return None
