"""Whether a combinational block can leave a variable holding its old value: some path through its statement
assigns a variable that another path does not, and the variable was not assigned before."""
from __future__ import annotations

from ...traversal.iterative_recursion import iterative
from ...syntax_kinds import FOR_LOOP_STATEMENT_KIND
from ...types import SyntaxNode
from ...traversal.visited_once import VisitedOnce
from ....caching.node_cache import MISSING, NodeCacheLike, extract_module_cache, node_cache_get, node_cache_put
from ....caching.tags import cache_tag
from .branches import SubtreeAssignmentTargets

_LATCH_TARGETS_INDEX_TAG = cache_tag("latch_assignment_targets_index", __name__)


def _is_for_loop_header_assignment(assignment: object) -> bool:
    """True for an assignment in the init or step clause of a `for` loop (`k = 0`, `k = k + 1`). A loop
    variable is a temporary, not storage the block leaves unassigned."""
    child = assignment
    seen = VisitedOnce()
    while seen.first_time(child):
        parent = getattr(child, "parent", None)
        if parent is None:
            return False
        if getattr(parent, "kind", None) == FOR_LOOP_STATEMENT_KIND:
            return child is not getattr(parent, "statement", None)
        child = parent
    return False


def _own_assignment_targets(node: object) -> frozenset[str]:
    from ...syntax_queries import assignment_target_names, is_assignment_expression

    if not is_assignment_expression(node) or _is_for_loop_header_assignment(node):
        return frozenset()
    return frozenset(assignment_target_names(node))


def _conditional_assignment_targets(statement: SyntaxNode, index: SubtreeAssignmentTargets | None = None) -> frozenset[str]:
    """The names assigned anywhere under `statement`, except the loop variable of a `for` header."""
    return (index or SubtreeAssignmentTargets(_own_assignment_targets)).of(statement)


@iterative(default=(False, set()))
def _analyze_statement_latch(
    statement: SyntaxNode, assigned_before: set[str], index: SubtreeAssignmentTargets | None = None
) -> tuple[bool, set[str]]:
    """Analyzes a statement or block for latch inference in combinational logic.

    Returns (has_latch, always_assigned_by_statement). `index` answers which names a statement assigns anywhere
    under it, once for the whole analysis.
    """
    from ...syntax_queries import (
        case_item_clause,
        case_statement_items,
        conditional_statement_body,
        conditional_statement_else_body,
        conditional_statement_has_else,
        has_default_case_item,
        is_block_statement,
        is_case_statement,
        is_conditional_statement,
        iter_statement_nodes,
        unconditional_assignment_targets,
    )

    index = index or SubtreeAssignmentTargets(_own_assignment_targets)
    if is_block_statement(statement):
        current_assigned = set(assigned_before)
        block_always: set[str] = set()
        for child in iter_statement_nodes(statement):
            has_latch, child_always = (yield _analyze_statement_latch.descend(child, current_assigned, index))
            if has_latch:
                return True, set()
            current_assigned.update(child_always)
            block_always.update(child_always)
        return False, block_always

    if is_conditional_statement(statement):
        body = conditional_statement_body(statement)
        has_else = conditional_statement_has_else(statement)
        if not has_else:
            if body is None:
                return False, set()
            targets = _conditional_assignment_targets(body, index)
            if any(name not in assigned_before for name in targets):
                return True, set()
            has_latch, _ = (yield _analyze_statement_latch.descend(body, assigned_before, index))
            return has_latch, set()

        else_body = conditional_statement_else_body(statement)
        if body is None or else_body is None:
            return False, set()

        has_latch_then, always_then = (yield _analyze_statement_latch.descend(body, assigned_before, index))
        if has_latch_then:
            return True, set()
        has_latch_else, always_else = (yield _analyze_statement_latch.descend(else_body, assigned_before, index))
        if has_latch_else:
            return True, set()

        targets_then = _conditional_assignment_targets(body, index)
        targets_else = _conditional_assignment_targets(else_body, index)

        # A target assigned in one branch but omitted in the other, and not assigned before, infers a latch
        asymmetric = (targets_then ^ targets_else) - assigned_before
        if asymmetric:
            return True, set()

        return False, (always_then & always_else)

    if is_case_statement(statement):
        items = case_statement_items(statement)
        has_default = has_default_case_item(statement)
        if not has_default:
            for it in items:
                clause = case_item_clause(it)
                if clause is not None:
                    targets = _conditional_assignment_targets(clause, index)
                    if any(name not in assigned_before for name in targets):
                        return True, set()
                    has_latch, _ = (yield _analyze_statement_latch.descend(clause, assigned_before, index))
                    if has_latch:
                        return True, set()
            return False, set()

        item_always = []
        item_targets_list = []
        for it in items:
            clause = case_item_clause(it)
            if clause is None:
                continue
            has_latch, always = (yield _analyze_statement_latch.descend(clause, assigned_before, index))
            if has_latch:
                return True, set()
            item_always.append(always)
            item_targets_list.append(_conditional_assignment_targets(clause, index))

        if item_targets_list:
            all_targets = frozenset().union(*item_targets_list)
            common_targets = frozenset.intersection(*item_targets_list)
            if any(name not in assigned_before for name in (all_targets - common_targets)):
                return True, set()
            always_all = set.intersection(*item_always) if item_always else set()
            return False, always_all
        return False, set()

    unconditional = unconditional_assignment_targets(statement)
    return False, unconditional


def _assignment_targets_index(statement: SyntaxNode, cache: object | None = None) -> SubtreeAssignmentTargets:
    """Return the shared `SubtreeAssignmentTargets` index for `statement`, kept in `cache` when provided."""
    module_cache = extract_module_cache(cache)
    cached = node_cache_get(module_cache, _LATCH_TARGETS_INDEX_TAG, statement)
    if cached is not MISSING:
        return cached  # type: ignore[return-value]
    index = SubtreeAssignmentTargets(_own_assignment_targets)
    node_cache_put(module_cache, _LATCH_TARGETS_INDEX_TAG, statement, index)
    return index


def has_latch_pattern(
    statement: SyntaxNode, assumed_assigned: frozenset[str] = frozenset(), cache: object | None = None
) -> bool:
    """True when some path through `statement` leaves a variable unassigned. Names in `assumed_assigned` count
    as assigned before the statement. `cache` is the module cache or a context that holds one."""
    index = _assignment_targets_index(statement, cache)
    has_latch, _ = _analyze_statement_latch(statement, set(assumed_assigned), index)
    return has_latch


def conditionally_assigned_names(statement: SyntaxNode, cache: object | None = None) -> frozenset[str]:
    """The names assigned anywhere under `statement`, except the loop variable of a `for` header."""
    return _conditional_assignment_targets(statement, _assignment_targets_index(statement, cache))


def block_local_conditional_targets(
    block_raw: object, statement: SyntaxNode, cache: object | None = None
) -> frozenset[str]:
    """Conditionally assigned names that only the procedural block `block_raw` reads or writes, each read after a
    write. Such a name holds no value between evaluations, so leaving it unassigned on a path is not a latch."""
    from ...syntax_queries import is_block_local_temporary

    index = _assignment_targets_index(statement, cache)
    candidates = _conditional_assignment_targets(statement, index)
    resolved_cache: NodeCacheLike | None = extract_module_cache(cache)
    if resolved_cache is None and len(candidates) > 1:
        resolved_cache = {}
    return frozenset(name for name in candidates if is_block_local_temporary(block_raw, name, cache=resolved_cache))
