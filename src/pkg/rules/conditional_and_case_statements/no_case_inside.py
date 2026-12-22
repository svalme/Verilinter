from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_case_inside_token
from ...parser.types import Token
from ...parser import token_rule_kinds
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule

if TYPE_CHECKING:
    from ...walk.context import Context


class NoCaseInsideRule(Rule):
    code = "NO_CASE_INSIDE"
    claim = Claim.CONVENTION
    message = "Use of case inside is discouraged in this RTL subset"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.INSIDE

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_case_inside_token(vnode.raw, ctx)
