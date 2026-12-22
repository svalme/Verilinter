from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_tranif_rtranif_token
from ...parser.types import Token
from ...parser import token_rule_kinds
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule

if TYPE_CHECKING:
    from ...walk.context import Context


class NoTranifRtranifRule(Rule):
    code = "NO_TRANIF_RTRANIF"
    claim = Claim.CONVENTION
    message = "Use of tranif/rtranif is discouraged in RTL; prefer explicit connectivity modeling instead"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.TRANIF_RTRANIF

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_tranif_rtranif_token(vnode.raw)
