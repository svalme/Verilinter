from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...classifiers.reset import block_reset
from ...parser.syntax import EdgeKind
from ...parser.types import ProceduralBlockNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


def _has_polarity_mismatch(vnode: BaseVNode, ctx: "Context") -> bool:
    """A reset signal the block shows (`classify_reset`, never the clock) whose suffix disagrees with its edge."""
    reset = block_reset(ctx, vnode)
    if not reset.is_async:
        return False
    for signal in reset.signals:
        suffixed = signal.path.endswith("_n") or signal.path.endswith("_b")
        if signal.edge is EdgeKind.NEGEDGE and not suffixed:
            return True
        if signal.edge is EdgeKind.POSEDGE and suffixed:
            return True
    return False


@rule_runner.register
class ResetSignalNamingRule(Rule):
    code = "RESET_SIGNAL_NAMING"
    claim = Claim.CONVENTION
    message = "Sensitivity-list signal's edge polarity does not match its _n/_b suffix convention"
    category = RuleCategory.RTL_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (ProceduralBlockNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return _has_polarity_mismatch(vnode, ctx)
