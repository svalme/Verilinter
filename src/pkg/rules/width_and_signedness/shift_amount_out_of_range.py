from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import binary_operands, is_shift_expression
from ...analysis.expressions.constant_evaluation import evaluate_constant_expression
from ...analysis.expressions.width_estimators import simple_expression_width_and_signed
from ...parser.types import BinaryExpressionNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ...resolvers.expression_type_resolver import expression_type_resolver_of
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


def _shift_amount_out_of_range(vnode: BaseVNode, ctx: "Context") -> bool:
    """True when `vnode` is a shift expression whose constant shift amount is
    negative or `>=` the shifted operand's declared width. Fires when the
    shifted operand has a recoverable width (slang's for a name, select, cast or call, else `simple_expression_width_and_signed`)
    and the shift amount is itself a recoverable compile-time constant.
    """
    if not is_shift_expression(vnode.raw):
        return False
    operands = binary_operands(vnode.raw)
    if operands is None:
        return False
    left, right = operands

    amount = evaluate_constant_expression(right, scope=ctx.scope())
    if amount is None:
        return False

    left_width, _ = expression_type_resolver_of(ctx.scope(), cache=ctx).width_and_signed(
        ctx.scope(), left, vnode.tree, simple_expression_width_and_signed
    )
    if not isinstance(left_width, int):
        return False

    return amount < 0 or amount >= left_width


@rule_runner.register
class ShiftAmountOutOfRangeRule(Rule):
    code = "SHIFT_AMOUNT_OUT_OF_RANGE"
    needs_file_widths = True
    claim = Claim.RISK
    skip_in_inactive_generate_branch = True
    message = "Constant shift amount is negative or exceeds the shifted operand's declared width"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BinaryExpressionNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return _shift_amount_out_of_range(vnode, ctx)
