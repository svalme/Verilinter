from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_string_type_node
from ...parser.types import KeywordTypeNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoStringTypeRule(Rule):
    code = "NO_STRING_TYPE"
    claim = Claim.CONVENTION
    message = "Use of string type is discouraged in synthesizable RTL; string is a simulation-only data type"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (KeywordTypeNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_string_type_node(vnode.raw)
