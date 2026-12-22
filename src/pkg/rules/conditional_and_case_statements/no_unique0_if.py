from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_unique0_if_token
from ...parser.types import Token
from ...parser import token_rule_kinds
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule

if TYPE_CHECKING:
    from ...walk.context import Context


class NoUnique0IfRule(Rule):
    code = "NO_UNIQUE0_IF"
    claim = Claim.CONVENTION
    message = "Use of unique0 if can overstate branch exclusivity assumptions"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.UNIQUE0

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_unique0_if_token(vnode.raw, ctx)
