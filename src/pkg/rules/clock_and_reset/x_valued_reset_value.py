from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...classifiers.reset_uses import is_within_async_reset_conditional
from ...parser.syntax import is_explicit_xz_literal
from ...parser.types import LITERAL_EXPRESSION_NODE_TYPES
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class AsyncResetXZValueRule(Rule):
    code = "ASYNC_RESET_XZ_VALUE"
    claim = Claim.RISK
    message = "Explicit X/Z literal assigned inside an async-reset conditional, defeating reset determinism"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = LITERAL_EXPRESSION_NODE_TYPES
    overlaps_with = ("EXPLICIT_XZ_LITERAL",)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_explicit_xz_literal(vnode.raw) and is_within_async_reset_conditional(ctx)
