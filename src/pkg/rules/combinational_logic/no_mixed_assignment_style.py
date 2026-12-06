from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_assignment_expression
from ...parser.types import BinaryExpressionNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoMixedAssignmentStyleRule(Rule):
    code = "NO_MIXED_ASSIGNMENT_STYLE"
    claim = Claim.RISK
    message = "Mixed blocking and non-blocking assignments used in the same procedural block"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BinaryExpressionNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if not is_assignment_expression(vnode.raw):
            return False

        # Computed once per enclosing block by ProceduralBlockHandler rather
        # than re-derived here per node.
        block_frame = getattr(ctx, "block_frame", None)
        if block_frame is not None:
            return block_frame.mix_trigger is vnode.raw
        return getattr(ctx, "data", {}).get("mix_trigger") is vnode.raw
