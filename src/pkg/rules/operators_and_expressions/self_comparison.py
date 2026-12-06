from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.confidence import Confidence
from ...parser.syntax import comparison_operands, identifier_name, same_expression, unwrap_parentheses
from ...parser.types import BinaryExpressionNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class SelfComparisonRule(Rule):
    code = "SELF_COMPARISON"
    claim = Claim.RISK
    message = "Signal is compared with itself"
    category = RuleCategory.RTL_CORRECTNESS
    confidence = Confidence.DEFINITE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BinaryExpressionNode,)

    def applies(self, vnode: BaseVNode, _ctx: "Context") -> bool:
        operands = comparison_operands(vnode.raw)
        if operands is None:
            return False
        left, right, _op = operands
        if left is None or right is None:
            return False
        left, right = unwrap_parentheses(left), unwrap_parentheses(right)
        left_name = identifier_name(left)
        return left_name is not None and left_name == identifier_name(right) and same_expression(left, right)
