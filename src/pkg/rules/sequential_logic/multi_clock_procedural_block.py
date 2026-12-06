from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...classifiers.reset import block_reset
from ...parser.syntax import is_procedural_block
from ...parser.types import ProceduralBlockNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class MultiClockProceduralBlockRule(Rule):
    code = "MULTI_CLOCK_PROCEDURAL_BLOCK"
    claim = Claim.RISK
    message = "Procedural block has multiple clock signals or unhandled edge triggers"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (ProceduralBlockNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if not is_procedural_block(vnode.raw):
            return False
        reset = block_reset(ctx, vnode)
        signals = [path for _edge, path in reset.edges]
        unique = set(signals)
        if len(signals) != len(unique):
            return True  # the same signal on two edges (`posedge clk or negedge clk`)
        if len(unique) <= 1:
            return False
        # One edge signal is the clock; the others must be resets the block shows (`classify_reset`).
        clocks = unique - (reset.evidence if reset.is_async else frozenset())
        return len(clocks) != 1
