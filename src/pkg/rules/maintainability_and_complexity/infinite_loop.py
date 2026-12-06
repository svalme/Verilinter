from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.confidence import Confidence
from ...analysis.structures.loops import is_infinite_loop
from ...parser.types import (
    DoWhileStatementNode,
    ForLoopStatementNode,
    ForeverStatementNode,
    LoopStatementNode,
)
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class InfiniteLoopRule(Rule):
    code = "INFINITELOOP"
    claim = Claim.RISK
    message = "Infinite loop condition is always true and lacks exit or timing control"
    category = RuleCategory.RTL_CORRECTNESS
    confidence = Confidence.HEURISTIC
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (
        ForeverStatementNode,
        LoopStatementNode,
        DoWhileStatementNode,
        ForLoopStatementNode,
    )

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        try:
            scope = ctx.scope()
        except Exception:
            scope = None
        return is_infinite_loop(vnode.raw, scope=scope)
