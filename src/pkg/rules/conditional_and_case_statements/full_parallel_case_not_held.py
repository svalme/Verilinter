from typing import TYPE_CHECKING

from ...parser.syntax import (
    case_is_provably_not_full,
    case_selector_expression,
    case_statement_pragmas,
    has_case_overlapping_items,
    is_case_statement,
    simple_expression_width_and_signed,
)
from ...parser.types import CaseStatementNode
from ...resolvers.expression_type_resolver import expression_type_resolver_of
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context

def _pragma_claim_fails(vnode: BaseVNode, ctx: "Context") -> bool:
    """True when the case carries `full_case` and is provably not full, or carries `parallel_case` and has overlapping
    items."""
    raw = vnode.raw
    if not is_case_statement(raw):
        return False
    pragmas = case_statement_pragmas(raw, vnode.tree)
    if "parallel_case" in pragmas and has_case_overlapping_items(raw):
        return True
    if "full_case" not in pragmas:
        return False
    width, _ = expression_type_resolver_of(ctx.scope(), cache=ctx).width_and_signed(
        ctx.scope(), case_selector_expression(raw), vnode.tree, simple_expression_width_and_signed
    )
    return case_is_provably_not_full(raw, width)


@rule_runner.register
class FullParallelCaseNotHeldRule(Rule):
    """Flags a `full_case` or `parallel_case` pragma on a case statement that is provably not full or not parallel.
    The pragma is a tool directive (the standard has no such pragma): it tells a synthesis tool to treat the case as
    covering every value, or as having no overlap, whatever the simulation does. The language accepts the code, and a
    case whose constant items leave a selector value unmatched, or overlap, makes the pragma false, so synthesis and
    simulation can differ. A risk: the code shows the claim does not hold, not that a mismatch happens. The pragma
    itself is `NO_FULL_PARALLEL_CASE`."""

    code = "FULL_PARALLEL_CASE_NOT_HELD"

    needs_file_widths = True
    claim = "risk"
    message = "full_case/parallel_case pragma on a case that is not full or not parallel"
    category = "rtl_correctness"
    default_profiles = ("rtl_strict", "sv_rtl_subset")
    target_node_types = (CaseStatementNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return _pragma_claim_fails(vnode, ctx)
