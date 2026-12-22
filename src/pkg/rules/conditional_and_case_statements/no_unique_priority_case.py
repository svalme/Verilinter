from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_unique_priority_case_token
from ...parser.types import Token
from ...parser import token_rule_kinds
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule

if TYPE_CHECKING:
    from ...walk.context import Context


class NoUniquePriorityCaseRule(Rule):
    code = "NO_UNIQUE_PRIORITY_CASE"
    claim = Claim.CONVENTION
    message = "Use of unique/priority case can overstate case completeness or exclusivity"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.UNIQUE_PRIORITY

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_unique_priority_case_token(vnode.raw, ctx)
