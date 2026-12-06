from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_covergroup_declaration_node
from ...parser.types import CovergroupDeclarationNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoCovergroupDeclarationRule(Rule):
    code = "NO_COVERGROUP_DECLARATION"
    claim = Claim.CONVENTION
    message = "Use of covergroup declarations is discouraged in synthesizable RTL"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (CovergroupDeclarationNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_covergroup_declaration_node(vnode.raw)
