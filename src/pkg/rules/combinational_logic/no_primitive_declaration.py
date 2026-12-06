from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_primitive_declaration_node
from ...parser.types import PrimitiveDeclarationNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoPrimitiveDeclarationRule(Rule):
    code = "NO_PRIMITIVE_DECLARATION"
    claim = Claim.CONVENTION
    message = "Use of user-defined primitive (UDP) declarations is discouraged in synthesizable RTL"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (PrimitiveDeclarationNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_primitive_declaration_node(vnode.raw)
