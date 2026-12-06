from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_priority_if_token
from ...parser.types import Token
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoPriorityIfRule(Rule):
    code = "NO_PRIORITY_IF"
    claim = Claim.CONVENTION
    message = "Use of priority if can overstate branch ordering assumptions"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (Token,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_priority_if_token(vnode.raw, ctx)
