from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_loop_generate_node
from ...parser.types import LoopGenerateNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoGenerateForRule(Rule):
    code = "NO_GENERATE_FOR"
    claim = Claim.CONVENTION
    message = "Use of generate-for loops can make structural intent harder to follow"
    category = RuleCategory.RTL_SUBSET
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (LoopGenerateNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_loop_generate_node(vnode.raw)
