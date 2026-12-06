from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...constructs.case_statement import case_statement_view
from ...parser.syntax import CasePragma
from ...analysis.expressions.width_estimators import simple_expression_width_and_signed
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
    case = case_statement_view(vnode.raw)
    if case is None:
        return False
    pragmas = case.pragmas(vnode.tree)
    if CasePragma.PARALLEL_CASE in pragmas and case.has_overlapping_items:
        return True
    if CasePragma.FULL_CASE not in pragmas:
        return False
    width, _ = expression_type_resolver_of(ctx.scope(), cache=ctx).width_and_signed(
        ctx.scope(), case.selector, vnode.tree, simple_expression_width_and_signed
    )
    return case.is_provably_not_full(width)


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
    claim = Claim.RISK
    message = "full_case/parallel_case pragma on a case that is not full or not parallel"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (CaseStatementNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return _pragma_claim_fails(vnode, ctx)
