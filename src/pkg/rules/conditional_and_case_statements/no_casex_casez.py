from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_casex_casez_token
from ...parser.types import Token
from ...parser import token_rule_kinds
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule

if TYPE_CHECKING:
    from ...walk.context import Context


class NoCaseXCaseZRule(Rule):
    code = "NO_CASEX_CASEZ"
    claim = Claim.CONVENTION
    message = "Use of casex/casez can hide X/Z mismatches"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.CASE_STYLE

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_casex_casez_token(vnode.raw)
