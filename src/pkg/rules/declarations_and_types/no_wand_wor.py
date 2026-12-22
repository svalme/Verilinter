from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_wand_wor_token
from ...parser.types import Token
from ...parser import token_rule_kinds
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule

if TYPE_CHECKING:
    from ...walk.context import Context


class NoWandWorRule(Rule):
    code = "NO_WAND_WOR"
    claim = Claim.CONVENTION
    message = "Use of wand/wor is discouraged in RTL; prefer explicit logic composition instead"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.WAND_WOR

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_wand_wor_token(vnode.raw)
