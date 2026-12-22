from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_wait_token
from ....parser.types import Token
from ....parser import token_rule_kinds
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule

if TYPE_CHECKING:
    from ....walk.context import Context


class NoWaitStatementRule(Rule):
    code = "NO_WAIT_STATEMENT"
    claim = Claim.CONVENTION
    message = "Use of wait statements is discouraged in synthesizable RTL"
    category = RuleCategory.RTL_SUBSET
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.WAIT

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_wait_token(vnode.raw)
