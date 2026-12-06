from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_delay_control_node
from ....parser.types import DELAY_CONTROL_NODE_TYPES
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule
from ...rule_runner import rule_runner

if TYPE_CHECKING:
    from ....walk.context import Context


@rule_runner.register
class NoDelayControlRule(Rule):
    code = "NO_DELAY_CONTROL"
    claim = Claim.CONVENTION
    message = "Use of delay controls (#delay) is discouraged in synthesizable RTL; delays are simulation-only timing"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = DELAY_CONTROL_NODE_TYPES

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_delay_control_node(vnode.raw)
