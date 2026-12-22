from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import (
    enclosing_combinational_style_always_block,
    is_nonblocking_assignment_operator,
)
from ...parser.types import Token
from ...parser import token_rule_kinds
from ...vnodes.base_vnode import BaseVNode
from ...walk.context import Context, ContextFlag
from ..base_rule import Rule

class NoNonBlockingAssignmentInCombRule(Rule):
    code = "NO_NONBLOCKING_COMBINATIONAL"
    claim = Claim.RISK
    message = "Non-blocking assignment used in combinational logic"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.NONBLOCKING_ASSIGNMENT

    def applies(self, vnode: BaseVNode, ctx: Context) -> bool:
        # `<=` is also the less-than-or-equal comparison; only the operator of a non-blocking assignment counts.
        holder = next((ancestor.raw for ancestor in ctx.iter_ancestors() if ancestor.raw is not vnode.raw), None)
        if not is_nonblocking_assignment_operator(vnode.raw, holder):
            return False
        # `always_comb` is the SystemVerilog-only spelling; classic Verilog writes the
        # same combinational intent as a plain `always @*` / `always @(*)` / `always
        # @(a or b)` block, which parses to a generic AlwaysBlock and never sets
        # ContextFlag.ALWAYS_COMB. Without this, the same bug shape went uncaught in
        # any file that can't use `always_comb`.
        return ctx.has(ContextFlag.ALWAYS_COMB) or enclosing_combinational_style_always_block(ctx) is not None
