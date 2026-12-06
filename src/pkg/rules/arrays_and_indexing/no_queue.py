from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_queue_dimension_node
from ...parser.types import QueueDimensionSpecifierNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoQueueRule(Rule):
    code = "NO_QUEUE"
    claim = Claim.CONVENTION
    message = "Use of queue declarations (arr[$]) is discouraged in synthesizable RTL; queues are a dynamic, software-oriented SystemVerilog construct"
    category = RuleCategory.SV_SUBSET
    default_profiles = ("sv_rtl_subset",)
    target_node_types = (QueueDimensionSpecifierNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_queue_dimension_node(vnode.raw)
