from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_inside_operator_token
from ...parser.types import Token
from ...parser import token_rule_kinds
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule

if TYPE_CHECKING:
    from ...walk.context import Context


class NoInsideOperatorRule(Rule):
    code = "NO_INSIDE_OPERATOR"
    claim = Claim.CONVENTION
    message = "Use of the inside operator is discouraged in this RTL subset"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.INSIDE

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_inside_operator_token(vnode.raw, ctx)
