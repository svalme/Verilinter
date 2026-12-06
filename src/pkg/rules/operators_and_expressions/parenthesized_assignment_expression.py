from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import ExpressionAssignmentUse, assignment_expression_use
from ...parser.types import BinaryExpressionNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class ParenthesizedAssignmentExpressionRule(Rule):
    """Flags an assignment written in parentheses inside an expression in procedural code (`if ((a = b))`,
    `x = (a = b) ? y : z`). The language accepts it, and it reads like a comparison typed with one `=`, so the
    finding is a risk: nothing in the code shows the assignment was meant. An assignment without the parentheses, or
    outside procedural code, is rejected and is `ASSIGNEQEXPR`."""

    code = "PARENTHESIZED_ASSIGNMENT_EXPRESSION"
    claim = Claim.RISK
    message = "Assignment '=' inside a parenthesized expression; was '==' intended, or use a separate statement"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BinaryExpressionNode,)

    def applies(self, vnode: BaseVNode, _ctx: "Context") -> bool:
        return assignment_expression_use(vnode.raw) is ExpressionAssignmentUse.ACCEPTED
