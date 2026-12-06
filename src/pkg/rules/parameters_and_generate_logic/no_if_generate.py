from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_if_generate_node
from ...parser.types import IfGenerateNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoIfGenerateRule(Rule):
    code = "NO_IF_GENERATE"
    claim = Claim.CONVENTION
    message = "Use of if-generate can make structural intent harder to follow"
    category = RuleCategory.RTL_SUBSET
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (IfGenerateNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_if_generate_node(vnode.raw)
