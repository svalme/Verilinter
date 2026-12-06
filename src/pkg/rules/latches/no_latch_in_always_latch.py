from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_always_latch_block, procedural_block_statement
from ...analysis.assignments.latch import has_latch_pattern
from ...parser.types import ProceduralBlockNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoLatchInAlwaysLatchRule(Rule):
    code = "NO_LATCH_IN_ALWAYS_LATCH"
    claim = Claim.RISK
    message = "No latches detected in always_latch block; block specifies complete combinational logic without latch-like storage"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (ProceduralBlockNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if not is_always_latch_block(vnode.raw):
            return False

        statement = procedural_block_statement(vnode.raw)
        if statement is None:
            return False

        return not has_latch_pattern(statement)
