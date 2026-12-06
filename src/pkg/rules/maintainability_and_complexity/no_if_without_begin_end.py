from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_unwrapped_else_body, is_unwrapped_if_body
from ...parser.types import ConditionalStatementNode, ElseClauseNode, IfGenerateNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoIfWithoutBeginEndRule(Rule):
    code = "NO_IF_WITHOUT_BEGIN_END"
    claim = Claim.CONVENTION
    message = "`if` branch is a single statement not wrapped in begin/end"
    category = RuleCategory.RTL_SUBSET
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (ConditionalStatementNode, IfGenerateNode)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_unwrapped_if_body(vnode.raw)


@rule_runner.register
class NoElseWithoutBeginEndRule(Rule):
    code = "NO_ELSE_WITHOUT_BEGIN_END"
    claim = Claim.CONVENTION
    message = "`else` branch is a single statement not wrapped in begin/end"
    category = RuleCategory.RTL_SUBSET
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (ElseClauseNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_unwrapped_else_body(vnode.raw)
