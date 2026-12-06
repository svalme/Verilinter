from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_simulation_control_task
from ....parser.types import SystemNameNode
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule
from ...rule_runner import rule_runner

if TYPE_CHECKING:
    from ....walk.context import Context


@rule_runner.register
class NoSimulationControlTaskRule(Rule):
    code = "NO_SIMULATION_CONTROL_TASK"
    claim = Claim.CONVENTION
    message = "Use of $stop/$finish is discouraged in synthesizable RTL; these are simulation-only control tasks"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (SystemNameNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_simulation_control_task(vnode.raw)
