from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...classifiers.reset_uses import is_async_reset_read_as_data
from ...parser.types import IDENTIFIER_NAME_NODE_TYPES
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class AsyncResetAsDataRule(Rule):
    code = "ASYNC_RESET_AS_DATA"
    claim = Claim.RISK
    message = "Asynchronous reset signal read as a data operand"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = IDENTIFIER_NAME_NODE_TYPES

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_async_reset_read_as_data(vnode, ctx)
