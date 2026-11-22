from typing import TYPE_CHECKING

from ...parser.syntax import (
    assignment_target_names,
    FOR_LOOP_STATEMENT_KIND,
    case_item_clause,
    case_statement_items,
    conditional_statement_body,
    conditional_statement_else_body,
    conditional_statement_has_else,
    expression_statement_expression,
    has_default_case_item,
    is_always_comb_block,
    is_combinational_style_always_block,
    is_block_statement,
    is_case_statement,
    is_conditional_statement,
    is_assignment_expression,
    is_block_local_temporary,
    SubtreeAssignmentTargets,
    iter_statement_nodes,
    procedural_block_statement,
    unconditional_assignment_targets,
)
from ...parser.iterative_recursion import iterative
from ...parser.visited_once import VisitedOnce
from ...parser.types import ProceduralBlockNode, SyntaxNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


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


def has_latch_pattern(statement: SyntaxNode, assumed_assigned: frozenset[str] = frozenset()) -> bool:
    """True when some path through `statement` leaves a variable unassigned. Names in `assumed_assigned` count
    as assigned before the statement."""
    has_latch, _ = _analyze_statement_latch(statement, set(assumed_assigned))
    return has_latch


_has_latch_pattern = has_latch_pattern



@rule_runner.register
class NoLatchInAlwaysCombRule(Rule):
    code = "NO_LATCH_IN_ALWAYS_COMB"
    message = "always_comb block contains a conditional-only assignment that can infer latch-like storage"
    category = "rtl_correctness"
    default_profiles = ("rtl_strict", "sv_rtl_subset", "legacy_verilog")
    target_node_types = (ProceduralBlockNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if is_always_comb_block(vnode.raw):
            statement = procedural_block_statement(vnode.raw)
        elif is_combinational_style_always_block(vnode.raw):
            # A classic `always @*` or `always @(a or b)`: the body sits under the timing control.
            statement = procedural_block_statement(procedural_block_statement(vnode.raw))
        else:
            return False
        if statement is None:
            return False

        if not _has_latch_pattern(statement):
            return False
        temporaries = self._block_local_temporaries(vnode, ctx, statement)
        return _has_latch_pattern(statement, temporaries) if temporaries else True

    @staticmethod
    def _block_local_temporaries(vnode: BaseVNode, ctx: "Context", statement: SyntaxNode) -> frozenset[str]:
        """Conditionally assigned names that only this block reads or writes, each read after a write.

        Such a name holds no value between evaluations, so leaving it unassigned on a path is not a latch."""
        return frozenset(
            name for name in _conditional_assignment_targets(statement) if is_block_local_temporary(vnode.raw, name)
        )
