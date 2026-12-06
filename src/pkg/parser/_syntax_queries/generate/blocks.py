"""Generate-block shape queries: labeled/unlabeled `begin...end` bodies of
if/loop/case-generate branches, and label redefinition between generate constructs."""

from ...traversal.visited_once import VisitedOnce
from ...syntax_kinds import (
    GENERATE_BLOCK_KIND,
    GENVAR_KEYWORD_KIND,
    GENERATE_REGION_KIND,
)
from ..node_kind_checks import is_case_generate_node, is_if_generate_node, is_loop_generate_node


def is_generate_block_node(raw: object) -> bool:
    return getattr(raw, "kind", None) == GENERATE_BLOCK_KIND


def loop_generate_genvar_name(raw: object) -> str | None:
    """Name of the genvar declared inline in a generate-for header
    (`for (genvar i = 0; ...)`), or None when the loop reuses an outer genvar.

    The inline genvar name is a bare token, not a `DeclaratorSyntax`.
    """
    genvar_token = getattr(raw, "genvar", None)
    if getattr(genvar_token, "kind", None) != GENVAR_KEYWORD_KIND:
        return None
    ident = getattr(raw, "identifier", None)
    val = getattr(ident, "value", None)
    return val if isinstance(val, str) and val else None


def is_unlabeled_generate_block(raw: object) -> bool:
    """True if `raw` is a `GenerateBlockSyntax` (the `begin ... end` body of an
    if/loop/case-generate branch, or a bare nested block directly inside a
    `generate` region) with no `: label` on its `begin`.

    An unlabeled generate block still gets an implicit `genblkN` name during
    elaboration, but that name is index-based and shifts if a sibling branch is
    added or removed -- an explicit label keeps hierarchical paths (and
    waveform/debug views) stable. The unwrapped single-statement generate body
    (`if (cond) wire w;`, no `begin`/`end` at all) is a different, unnamed shape
    entirely -- it never becomes a `GenerateBlockSyntax`, so it is intentionally
    not covered here.
    """
    return is_generate_block_node(raw) and getattr(raw, "beginName", None) is None


def generate_block_label(raw: object) -> str | None:
    """The `: label` of a generate block's `begin`, or None when it has none."""
    if not is_generate_block_node(raw):
        return None
    begin_name = getattr(raw, "beginName", None)
    value = getattr(getattr(begin_name, "name", None), "value", None)
    return value if isinstance(value, str) and value else None


def generate_construct_labels(raw: object) -> set[str]:
    """The explicit labels the generate blocks of one construct can put in their scope: an if-generate
    with its whole else and else-if chain, a case-generate, a loop-generate, or a bare generate block.

    Only one branch of an if or case is elaborated, so the branches of one construct never coexist and may
    share a label; the construct's labels are the names it can add to the scope that holds it."""

    found: list[str | None] = []
    if is_if_generate_node(raw):
        node: object = raw
        seen = VisitedOnce()
        while seen.first_time(node):
            found.append(generate_block_label(getattr(node, "block", None)))
            clause = getattr(getattr(node, "elseClause", None), "clause", None)
            if not is_if_generate_node(clause):
                found.append(generate_block_label(clause))
                break
            node = clause
    elif is_case_generate_node(raw):
        found.extend(generate_block_label(getattr(item, "clause", None)) for item in getattr(raw, "items", None) or ())
    elif is_loop_generate_node(raw):
        found.append(generate_block_label(getattr(raw, "block", None)))
    else:
        found.append(generate_block_label(raw))
    return {label for label in found if label is not None}


def _scope_constructs(raw: object) -> list[object] | None:
    """The generate constructs written directly in the scope that holds `raw`, in source order, or None when
    `raw` is not itself one of them (a branch block, or the `else if` of a chain). A `generate ... endgenerate`
    region adds its members to the scope that holds it."""

    parent = getattr(raw, "parent", None)
    if getattr(parent, "members", None) is None:
        return None
    scope = parent
    seen = VisitedOnce()
    while getattr(scope, "kind", None) == GENERATE_REGION_KIND and seen.first_time(scope):
        scope = getattr(scope, "parent", None)
    members: list[object] = []
    for member in getattr(scope, "members", None) or ():
        if getattr(member, "kind", None) == GENERATE_REGION_KIND:
            members.extend(getattr(member, "members", None) or ())
        else:
            members.append(member)
    return members


def generate_label_redefined(raw: object) -> bool:
    """True if `raw` is a generate construct (an `if`, `case` or loop generate, or a bare generate block) that
    gives a block an explicit label an earlier generate construct in the same scope already uses.

    Two constructs in one scope are both elaborated, so their blocks coexist and a shared label is a
    redefinition, even when their conditions exclude each other. The branches of one construct are not
    compared with each other (see `generate_construct_labels`), and neither are labels in different scopes
    (another module, or a block nested inside a generate block). An unlabeled block has no label to share.
    """
    labels = generate_construct_labels(raw)
    if not labels:
        return False
    for member in _scope_constructs(raw) or ():
        if member is raw:
            return False
        if labels & generate_construct_labels(member):
            return True
    return False
