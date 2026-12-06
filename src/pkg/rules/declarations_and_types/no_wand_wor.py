from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_wand_wor_token
from ...parser.types import Token
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoWandWorRule(Rule):
    code = "NO_WAND_WOR"
    claim = Claim.CONVENTION
    message = "Use of wand/wor is discouraged in RTL; prefer explicit logic composition instead"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (Token,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_wand_wor_token(vnode.raw)
