from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_uwire_token
from ...parser.types import Token
from ...parser import token_rule_kinds
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule

if TYPE_CHECKING:
    from ...walk.context import Context


class NoUwireRule(Rule):
    code = "NO_UWIRE"
    claim = Claim.CONVENTION
    message = "Use of uwire is discouraged in RTL; prefer explicit wire/tri declarations"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.UWIRE

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_uwire_token(vnode.raw)
