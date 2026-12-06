from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.confidence import Confidence
from ...parser.syntax import comparison_operands
from ...analysis.structures.loop_variables import is_non_negative_loop_variable
from ...parser.types import BinaryExpressionNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner
from .operand import classify_operand

if TYPE_CHECKING:
    from ...walk.context import Context

_RELATIONAL = {"<", "<=", ">", ">="}
_EQUALITY = {"==", "!=", "===", "!==", "==?", "!=?"}


def _comparison_signedness_mismatch(vnode: BaseVNode, ctx: "Context") -> bool:
    operands = comparison_operands(vnode.raw)
    if operands is None:
        return False
    left, right, op = operands
    if left is None or right is None or op not in _RELATIONAL | _EQUALITY:
        return False
    scope = ctx.scope() if callable(getattr(ctx, "scope", None)) else None
    operand_l = classify_operand(scope, left, vnode.tree, use_file_widths=True, cache=ctx)
    operand_r = classify_operand(scope, right, vnode.tree, use_file_widths=True, cache=ctx)
    # A signed literal that is not negative (`5`, `4'sd1`) has the same value read as signed or unsigned. A based literal
    # without `s` (`4'd5`) is unsigned and makes the comparison unsigned, so it is compared by its sign.
    if any(o.is_literal and o.value >= 0 and o.signed is not False for o in (operand_l, operand_r)):
        return False
    # a constant whose type came from its value has no declared sign; a written or language-supplied type does
    if any(o.is_constant_symbol and not o.is_checkable_constant for o in (operand_l, operand_r)):
        return False
    # a localparam or enum member with a non-negative value reads the same signed or unsigned
    if operand_l.has_fixed_non_negative_value or operand_r.has_fixed_non_negative_value:
        return False
    # a signed loop variable that starts at a non-negative constant and only counts up is never negative
    if is_non_negative_loop_variable(left) or is_non_negative_loop_variable(right):
        return False
    width_l, signed_l = operand_l.width, operand_l.signed
    width_r, signed_r = operand_r.width, operand_r.signed
    if signed_l is None or signed_r is None or signed_l == signed_r:
        return False
    if op in _RELATIONAL:
        return True
    # Equal-width operands compare identically as signed or unsigned bit patterns.
    return isinstance(width_l, int) and isinstance(width_r, int) and width_l != width_r


@rule_runner.register
class ComparisonSignednessMismatchRule(Rule):
    code = "COMPARISON_SIGNEDNESS_MISMATCH"
    needs_file_widths = True
    claim = Claim.RISK
    message = "Comparison mixes signed and unsigned operands"
    category = RuleCategory.RTL_CORRECTNESS
    confidence = Confidence.HEURISTIC
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BinaryExpressionNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return _comparison_signedness_mismatch(vnode, ctx)
