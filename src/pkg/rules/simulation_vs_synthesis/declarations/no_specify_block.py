from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_specify_block_node
from ....parser.types import SpecifyBlockNode
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule
from ...rule_runner import rule_runner

if TYPE_CHECKING:
    from ....walk.context import Context


@rule_runner.register
class NoSpecifyBlockRule(Rule):
    code = "NO_SPECIFY_BLOCK"
    claim = Claim.CONVENTION
    message = "Use of specify blocks is discouraged in synthesizable RTL; pin-to-pin timing modeling is not synthesizable"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (SpecifyBlockNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_specify_block_node(vnode.raw)
