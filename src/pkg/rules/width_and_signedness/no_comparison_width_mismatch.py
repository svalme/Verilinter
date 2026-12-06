from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import comparison_operands
from ...parser.types import BinaryExpressionNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner
from .operand import classify_operand

if TYPE_CHECKING:
    from ...walk.context import Context


def _comparison_width_mismatch(vnode: BaseVNode, ctx: "Context") -> tuple[int, int] | None:
    """Return `(left_width, right_width)` if `vnode` is a comparison expression
    whose operand widths are known and differ, or where one operand is a known width
    and the other is a constant integer literal outside that operand's representable
    range.
    """
    raw = vnode.raw
    operands = comparison_operands(raw)
    if operands is None:
        return None
    left, right, _op = operands
    if left is None or right is None:
        return None

    scope = ctx.scope() if callable(getattr(ctx, "scope", None)) else None

    operand_l = classify_operand(scope, left, vnode.tree, use_file_widths=True, cache=ctx)
    operand_r = classify_operand(scope, right, vnode.tree, use_file_widths=True, cache=ctx)
    wl, sl_l = operand_l.width, operand_l.signed
    wr, sl_r = operand_r.width, operand_r.signed

    # Case A: Both operand widths are known
    if isinstance(wl, int) and isinstance(wr, int):
        if wl != wr:
            return wl, wr
        return None

    # Case B: Left operand width is known, right operand is a constant integer literal
    if isinstance(wl, int) and wl > 0:
        val = operand_r.value
        if val is not None:
            is_signed = bool(sl_l)
            if not is_signed:
                # Unsigned representable range: [0, 2^wl - 1]
                if val < 0:
                    req_bits = max(1, abs(val).bit_length()) + 1
                    return wl, req_bits
                if val.bit_length() > wl:
                    return wl, max(1, val.bit_length())
            else:
                # Signed representable range: [-2^(wl-1), 2^(wl-1) - 1]
                min_val = -(1 << (wl - 1))
                max_val = (1 << (wl - 1)) - 1
                if val < min_val or val > max_val:
                    req_bits = max(1, abs(val).bit_length()) + 1
                    return wl, req_bits

    # Case C: Right operand width is known, left operand is a constant integer literal
    if isinstance(wr, int) and wr > 0:
        val = operand_l.value
        if val is not None:
            is_signed = bool(sl_r)
            if not is_signed:
                # Unsigned representable range: [0, 2^wr - 1]
                if val < 0:
                    req_bits = max(1, abs(val).bit_length()) + 1
                    return req_bits, wr
                if val.bit_length() > wr:
                    return max(1, val.bit_length()), wr
            else:
                # Signed representable range: [-2^(wr-1), 2^(wr-1) - 1]
                min_val = -(1 << (wr - 1))
                max_val = (1 << (wr - 1)) - 1
                if val < min_val or val > max_val:
                    req_bits = max(1, abs(val).bit_length()) + 1
                    return req_bits, wr

    return None


@rule_runner.register
class ComparisonWidthMismatchRule(Rule):
    code = "COMPARISON_WIDTH_MISMATCH"
    needs_file_widths = True
    claim = Claim.RISK
    skip_in_inactive_generate_branch = True
    message = "Comparison operands have mismatched bit widths"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BinaryExpressionNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return _comparison_width_mismatch(vnode, ctx) is not None
