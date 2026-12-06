from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_real_type_node
from ...parser.types import KeywordTypeNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoRealTypeRule(Rule):
    code = "NO_REAL_TYPE"
    claim = Claim.CONVENTION
    message = "Use of real/shortreal/realtime types is discouraged in synthesizable RTL; floating-point types are not synthesizable"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (KeywordTypeNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_real_type_node(vnode.raw)
