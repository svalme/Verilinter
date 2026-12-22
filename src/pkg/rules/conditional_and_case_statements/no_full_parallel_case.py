from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import has_full_parallel_case_pragma, is_case_keyword_token
from ...parser.types import Token
from ...parser import token_rule_kinds
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule

if TYPE_CHECKING:
    from ...walk.context import Context


class NoFullParallelCaseRule(Rule):
    code = "NO_FULL_PARALLEL_CASE"
    claim = Claim.CONVENTION
    message = "Use of full_case / parallel_case pragmas can hide real case coverage issues"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.CASE_KEYWORD

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_case_keyword_token(vnode.raw) and has_full_parallel_case_pragma(vnode.raw, vnode.tree)
