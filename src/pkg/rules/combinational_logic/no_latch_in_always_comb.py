from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_always_comb_block, is_combinational_style_always_block, procedural_block_statement
from ...analysis.assignments.latch import block_local_conditional_targets, has_latch_pattern
from ...parser.types import ProceduralBlockNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoLatchInAlwaysCombRule(Rule):
    code = "NO_LATCH_IN_ALWAYS_COMB"
    claim = Claim.RISK
    mechanism = "omission"
    message = "always_comb block contains a conditional-only assignment that can infer latch-like storage"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (ProceduralBlockNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if is_always_comb_block(vnode.raw):
            statement = procedural_block_statement(vnode.raw)
        elif is_combinational_style_always_block(vnode.raw):
            # A classic `always @*` or `always @(a or b)`: the body sits under the timing control.
            statement = procedural_block_statement(procedural_block_statement(vnode.raw))
        else:
            return False
        if statement is None:
            return False

        if not has_latch_pattern(statement, cache=ctx):
            return False
        temporaries = block_local_conditional_targets(vnode.raw, statement, cache=ctx)
        return has_latch_pattern(statement, temporaries, cache=ctx) if temporaries else True
