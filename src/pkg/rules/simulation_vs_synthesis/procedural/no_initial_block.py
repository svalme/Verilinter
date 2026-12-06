from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_initial_block
from ....parser.types import ProceduralBlockNode
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule
from ...rule_runner import rule_runner

if TYPE_CHECKING:
    from ....walk.context import Context


@rule_runner.register
class NoInitialBlockRule(Rule):
    code = "NO_INITIAL_BLOCK"
    claim = Claim.CONVENTION
    message = "Use of initial blocks can be unsafe in synthesizable RTL"
    category = RuleCategory.RTL_SUBSET
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (ProceduralBlockNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_initial_block(vnode.raw)
