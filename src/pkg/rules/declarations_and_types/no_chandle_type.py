from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_chandle_type_node
from ...parser.types import KeywordTypeNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoChandleTypeRule(Rule):
    code = "NO_CHANDLE_TYPE"
    claim = Claim.CONVENTION
    message = "Use of chandle type is discouraged in synthesizable RTL; chandle is a DPI-only handle type"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (KeywordTypeNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_chandle_type_node(vnode.raw)
