from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_display_system_task
from ....parser.types import SystemNameNode
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule
from ...rule_runner import rule_runner

if TYPE_CHECKING:
    from ....walk.context import Context


@rule_runner.register
class NoDisplaySystemTaskRule(Rule):
    code = "NO_DISPLAY_SYSTEM_TASK"
    claim = Claim.CONVENTION
    message = "Use of $display/$write/$monitor/$strobe-family system tasks is discouraged in synthesizable RTL; these are simulation-only debug output"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (SystemNameNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_display_system_task(vnode.raw)
