from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...analysis.expressions.constant_evaluation import is_conditional_constant_expression
from ...parser.types import ConditionalStatementNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner


@rule_runner.register
class ConditionalConstantExpressionRule(Rule):
    code = "CONDITIONAL_CONSTANT_EXPRESSION"
    claim = Claim.RISK
    message = "Conditional statement has a constant expression predicate"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (ConditionalStatementNode,)

    def applies(self, vnode: BaseVNode, _ctx: object) -> bool:
        return is_conditional_constant_expression(vnode.raw)
