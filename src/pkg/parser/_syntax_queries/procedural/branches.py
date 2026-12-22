"""Assignments inside a procedural block and the branch each one sits in: which statement owns it, and whether two branches can both run."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from ...traversal.visited_once import VisitedOnce
from ..node_chain import chain_value
from ....caching.node_cache import MISSING, NodeCacheLike, extract_module_cache, node_cache_get, node_cache_put
from ....caching.tags import cache_tag
from ...syntax_kinds import CASE_ITEM_KINDS, CASE_STATEMENT_KIND, EXPRESSION_STATEMENT_KIND, DEFAULT_CASE_ITEM_KIND
from ...traversal.preorder import preorder
from ...types import ProceduralBlockNode, SyntaxNode, SyntaxTree
from ..shared import identifier_name, same_expression
from .syntax_walks import node_syntax_children
from ..node_kind_checks import (
    is_assignment_expression,
    is_conditional_statement,
    is_case_generate_node,
    is_if_generate_node,
)
from ..case_shapes import has_default_case_item
from ..conditional_shapes import is_else_clause_node
from ...node_access import kind_of


BranchSignature = tuple[tuple[str, int], ...]


def _same_block_children(node: object) -> list[object]:
    return [child for child in node_syntax_children(node) if isinstance(child, SyntaxNode) and not isinstance(child, ProceduralBlockNode)]


def iter_assignment_nodes(node: SyntaxNode) -> Iterator[SyntaxNode]:

    if not isinstance(node, SyntaxNode):
        return

    for current in preorder(node, _same_block_children):
        if is_assignment_expression(current):
            yield current


class SubtreeAssignmentTargets:
    """The names assigned under a statement, answered for every statement of one analysis from one pass over the
    first statement asked about. Asking `iter_assignment_nodes` at each level of a chain of nested conditionals
    rescans every subtree, so `n` levels cost `n` squared; here each node is visited once. `own_targets(node)` is the
    set of names `node` itself assigns (empty for a node that is not an assignment). The record holds each node it
    has answered for, so a node's address stays its key."""

    def __init__(self, own_targets: Callable[[SyntaxNode], frozenset[str]]) -> None:
        self._own_targets = own_targets
        self._by_node: dict[int, tuple[object, frozenset[str]]] = {}

    def of(self, statement: SyntaxNode) -> frozenset[str]:
        known = self._by_node.get(id(statement))
        if known is None:
            self._record_subtree(statement)
            known = self._by_node[id(statement)]
        return known[1]

    def _record_subtree(self, root: SyntaxNode) -> None:
        visiting = VisitedOnce()
        stack: list[tuple[object, list[object] | None]] = [(root, None)]
        while stack:
            node, children = stack.pop()
            if children is not None:
                names = self._own_targets(node)
                for child in children:
                    below = self._by_node.get(id(child))
                    if below is not None and below[1]:
                        names = names | below[1]
                self._by_node[id(node)] = (node, names)
                continue
            if id(node) in self._by_node or not visiting.first_time(node):
                continue
            children = _same_block_children(node)
            stack.append((node, children))
            stack.extend((child, None) for child in reversed(children))


def _construct_identity(construct: object, tree: SyntaxTree | None = None) -> str:
    """Return a deterministic string identity for an enclosing branching construct.

    Uses `file:line:col` via the syntax tree's sourceManager when available. A
    construct produced by a macro expansion reports line and column 0 of a
    per-expansion buffer, so it is identified by its outermost expansion site
    in the real file plus its offset inside the macro body: two expansions of
    one macro, even on the same line, get different identities. Without a
    resolvable location the object id is used, which cannot collide within the
    one process a tree-less caller runs in.
    """
    source_range = getattr(construct, "sourceRange", None)
    start = getattr(source_range, "start", None)
    if start is not None and tree is not None and getattr(tree, "sourceManager", None) is not None:
        sm = tree.sourceManager
        try:
            if sm.isMacroLoc(start):
                expanded = sm.getFullyExpandedLoc(start)
                original = sm.getFullyOriginalLoc(start)
                return (
                    f"{sm.getFileName(expanded)}:{sm.getLineNumber(expanded)}:"
                    f"{sm.getColumnNumber(expanded)}@{expanded.offset}+{original.offset}"
                )
            return f"{sm.getFileName(start)}:{sm.getLineNumber(start)}:{sm.getColumnNumber(start)}"
        except Exception:
            pass
    return f"id:{id(construct)}"


def construct_branch_metadata(
    construct: object, tree: SyntaxTree | None = None, parent_signature: BranchSignature | None = None
) -> tuple[set[int] | None, BranchSignature]:
    """Return `(required_branches, parent_signature)` for a branching construct.

    For `if`/`else` (`ConditionalStatement`, `IfGenerate`):
        required_branches is `{0, 1}` if an `else` clause is present, else `None`.
    For `case` (`CaseStatement`, `CaseGenerate`):
        required_branches is `set(range(len(items)))` if a `default` case item or
        `unique`/`priority` qualifier is present, else `None`.

    `parent_signature` is the signature of the construct's own enclosing constructs when the caller already has it;
    without it the signature is worked out by walking up from the construct.
    """

    parent_sig = parent_signature if parent_signature is not None else branch_exclusivity_signature(construct, tree)
    return _required_branches(construct), parent_sig


def _required_branches(construct: object) -> set[int] | None:
    """The branches a construct needs to be complete, or None when it has no `else` or `default` to say so."""
    if is_conditional_statement(construct) or is_if_generate_node(construct):
        else_clause = getattr(construct, "elseClause", None)
        required_branches = {0, 1} if else_clause is not None else None
        return required_branches

    if kind_of(construct) == CASE_STATEMENT_KIND or is_case_generate_node(construct):
        items = getattr(construct, "items", ())
        has_default = has_default_case_item(construct) or any(
            kind_of(it) == DEFAULT_CASE_ITEM_KIND for it in items
        )
        unique_or_priority = getattr(construct, "uniqueOrPriority", None)
        has_unique_priority = bool(unique_or_priority)
        required_branches = (
            set(range(len(items))) if ((has_default or has_unique_priority) and len(items) > 0) else None
        )
        return required_branches

    return None


_SIGNATURE_TAG = cache_tag("branch_signature", __name__)
_CASE_ITEM_INDEX_TAG = cache_tag("case_item_index", __name__)


def _case_item_index(item: object, construct: object, cache: NodeCacheLike | None) -> int:
    """The place of `item` among the items of `construct`, or -1 when it is not one of them.

    With a cache the first question about a case numbers every item of it, so each later question is a lookup and a case of
    `n` items costs `n` steps instead of `n` squared. Without one the items are scanned for each question."""
    items = getattr(construct, "items", ())
    if cache is None:
        return next((index for index, candidate in enumerate(items) if candidate is item), -1)
    known = node_cache_get(cache, _CASE_ITEM_INDEX_TAG, item)
    if known is MISSING:
        for index, candidate in enumerate(items):
            node_cache_put(cache, _CASE_ITEM_INDEX_TAG, candidate, index)
        known = node_cache_get(cache, _CASE_ITEM_INDEX_TAG, item)
    return -1 if known is MISSING else int(known)


def _branch_link(
    node: object, parent: object, tree: SyntaxTree | None, cache: NodeCacheLike | None = None
) -> tuple[tuple[str, int], object] | None:
    """What the step from `node` up to its `parent` adds to a branch signature: `((construct identity, branch taken),
    the construct)` when the step leaves a branch of an enclosing construct, else None."""

    if is_else_clause_node(parent):
        construct = getattr(parent, "parent", None)
        if construct is not None:
            return (_construct_identity(construct, tree), 1), construct
    elif is_conditional_statement(parent) or is_if_generate_node(parent):
        primary = getattr(parent, "statement", None)
        if primary is None:
            primary = getattr(parent, "block", None)
        if node is primary:
            return (_construct_identity(parent, tree), 0), parent
    elif kind_of(parent) in CASE_ITEM_KINDS:
        clause = getattr(parent, "clause", None)
        if node is clause:
            construct = getattr(parent, "parent", None)
            if construct is not None and (
                kind_of(construct) == CASE_STATEMENT_KIND or is_case_generate_node(construct)
            ):
                branch_idx = _case_item_index(parent, construct, cache)
                if branch_idx >= 0:
                    return (_construct_identity(construct, tree), branch_idx), construct
    return None


def branch_exclusivity_signature(
    raw: object,
    tree: SyntaxTree | None = None,
    construct_registry: dict[str, tuple[set[int] | None, BranchSignature]] | None = None,
    cache: object | None = None,
) -> BranchSignature:
    """Return `((construct_identity, branch_taken), ...)` for every enclosing
    conditional construct (procedural `if`/`else`, generate `if`/`else`,
    procedural `case`, or generate `case`, mixed freely in any nesting order)
    between `raw` and the module root, outermost last.

    Generalizes `_enclosing_statement_parent`'s sibling-vs-branch distinction from
    "one target written twice in one block" to "any two nodes anywhere, possibly in
    different blocks or different generate branches entirely" -- exactly what
    `is_mutually_exclusive_branch_pair` needs to tell a real simultaneous conflict
    (multiple drivers, a dependency cycle) from two mutually-exclusive alternatives
    that can never both apply, whether the choice is made at elaboration time
    (`generate if (PARAM) ... else ...`, `case generate`, e.g. choosing a multiplier implementation)
    or at runtime (`if (rst) ... else ...`, procedural `case (state) ... endcase`).

    An `else if` chain works out correctly without special-casing it: each
    `ConditionalStatement`/`IfGenerate` in the chain is its own construct with its
    own identity, so a deeper `else if`'s branches only share a construct identity
    (and only conflict) with siblings under that same link of the chain.

    Construct identities are location-based (`file:line:col` via `_construct_identity`),
    making signatures deterministic across independent syntax trees, multi-process
    workers, and persistent cache storage.

    The signature of a node is what its own step up adds in front of the signature of its parent. With a `cache` (the
    module cache) the signature of every node on the way up is kept, so a node under a long chain of branches reads the
    first ancestor already known instead of walking to the root, and each step up is worked out once.
    """
    if not isinstance(raw, SyntaxNode):
        return ()

    tag = f"{_SIGNATURE_TAG}:{'registered' if construct_registry is not None else 'plain'}"
    module_cache = extract_module_cache(cache) if cache is not None else None
    created: list[tuple[str, object, BranchSignature]] = []  # (identity, construct, signature above it), outermost first

    def step(child: object, parent: object, signature: BranchSignature) -> BranchSignature:
        link = _branch_link(child, parent, tree, module_cache)
        if link is None:
            return signature
        (identity, branch), construct = link
        created.append((identity, construct, signature))
        return ((identity, branch),) + signature

    signature = chain_value(raw, cache, tag, lambda _last: (), step)

    if construct_registry is not None:
        for identity, construct, above in reversed(created):  # the innermost construct first, as a walk upward met them
            if identity not in construct_registry:
                construct_registry[identity] = (_required_branches(construct), above)

    return signature


def is_mutually_exclusive_branch_pair(sig_a: BranchSignature, sig_b: BranchSignature) -> bool:
    """True if `sig_a`/`sig_b` (each from `branch_exclusivity_signature`) share an
    enclosing `if`/`else` construct where they take different branches -- at most
    one of the two nodes they came from can ever execute or be elaborated, so a
    rule comparing them for a simultaneous conflict should treat the pair as safe
    rather than flag it. No shared construct at all is *not* exclusive: with no
    branching relationship between them, both can genuinely apply at once.
    """
    branch_by_construct = dict(sig_a)
    return any(
        construct_id in branch_by_construct and branch_by_construct[construct_id] != branch
        for construct_id, branch in sig_b
    )
