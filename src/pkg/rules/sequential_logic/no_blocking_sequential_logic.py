from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import (
    enclosing_combinational_style_always_block,
    is_blocking_assignment_token,
    is_in_for_loop_header,
)
from ...parser.types import Token
from ...parser import token_rule_kinds
from ...vnodes.base_vnode import BaseVNode
from ...walk.context import Context, ContextFlag
from ..base_rule import Rule

class NoBlockingAssignmentInSequentialRule(Rule):
    code = "NO_BLOCKING_SEQUENTIAL"
    claim = Claim.RISK
    message = "Blocking assignment used in sequential logic"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (Token,)
    target_token_kinds = token_rule_kinds.BLOCKING_ASSIGNMENT

    def applies(self, vnode: BaseVNode, ctx: Context) -> bool:
        if not is_blocking_assignment_token(vnode.raw):
            return False
        if not (ctx.has(ContextFlag.ALWAYS) or ctx.has(ContextFlag.ALWAYS_FF)):
            return False
        if is_in_for_loop_header(vnode.raw, ctx):
            return False
        # ContextFlag.ALWAYS is set for every plain `always` block, edge-triggered or
        # not -- a combinational-style block (`always @*`, `always @(*)`, or a
        # non-edge explicit list like `always @(a or b)`) is classic Verilog's
        # combinational spelling, where `=` is the *correct* assignment style.
        # Flagging it would report entirely correct code as "blocking assignment
        # used in sequential logic".
        return enclosing_combinational_style_always_block(ctx) is None
