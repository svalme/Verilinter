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
class AssignmentInExpressionRule(Rule):
    """Flags an assignment used as an expression where the language rejects it: not in parentheses (`if (a = b)`,
    `x = a = b`), or outside procedural code (a continuous assign, a parameter value, a generate condition). The
    usual cause is `=` typed for `==`. An assignment in parentheses in procedural code (`if ((a = b))`) is legal and
    is `PARENTHESIZED_ASSIGNMENT_EXPRESSION`."""

    code = "ASSIGNEQEXPR"
    claim = Claim.DEFECT
    message = "Assignment '=' inside expression; was '==' intended, or use a separate statement"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BinaryExpressionNode,)

    def applies(self, vnode: BaseVNode, _ctx: "Context") -> bool:
        return assignment_expression_use(vnode.raw) is ExpressionAssignmentUse.REJECTED
