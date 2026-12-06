from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...analysis.expressions.width_estimators import simple_expression_width_and_signed, natural_expression_width_and_signed
from ...analysis.assignments.assignment_records import assignment_target_and_rhs
from ...parser.types import BinaryExpressionNode, DeclaratorNode, ImplicitAnsiPortNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ...resolvers.expression_type_resolver import expression_type_resolver_of
from ..rule_runner import rule_runner
from .operand import target_width

if TYPE_CHECKING:
    from ...walk.context import Context


def _natural_result_width(vnode: BaseVNode, ctx: "Context", rhs: object) -> int | None:
    """Recover nested arithmetic capacity, conservatively skipping unknowns. An operand that is a numeric literal with
    no width of its own leaves the capacity unknown, but the other operands' capacity is a floor for it: a result
    already wider than the target loses bits whatever the literal is."""
    resolver = expression_type_resolver_of(ctx.scope(), cache=ctx)
    width, _signed = resolver.natural_width_and_signed(ctx.scope(), rhs, vnode.tree)
    if width is None:
        width, _signed = resolver.natural_width_and_signed(ctx.scope(), rhs, vnode.tree, floor=True)
    return width


def _arithmetic_result_truncation(vnode: BaseVNode, ctx: "Context") -> bool:
    symbol, right = assignment_target_and_rhs(ctx, vnode)
    if symbol is None or right is None:
        return False
    target = target_width(symbol, ctx.scope(), vnode.tree, cache=ctx)
    if target is None:
        return False
    # Ordinary value transfers belong to ASSIGNMENT_TRUNCATION. Keep direct
    # arithmetic here; for typed wrappers require additional product capacity.
    typed = expression_type_resolver_of(ctx.scope(), cache=ctx).type_of(
        ctx.scope(), right, vnode.tree, simple_expression_width_and_signed
    )
    # the width of the value transferred, or the floor of it (a conditional with an unsized literal arm)
    operand_width = typed.width if typed.type.is_width_known else typed.type.lower_bound
    result_width = _natural_result_width(vnode, ctx, right)
    if result_width is None or (operand_width is not None and result_width <= operand_width):
        return False

    return result_width > target


@rule_runner.register
class ArithmeticResultTruncationRule(Rule):
    """Flag recoverable arithmetic capacity exceeding the effective target.

    Full-product capacity is a lint policy, distinct from language expression
    sizing. Nested arithmetic and ternary branches are supported. Casts are
    explicit boundaries; addition carry-out is outside this policy.
    """

    code = "ARITHMETIC_RESULT_TRUNCATION"

    needs_file_widths = True
    claim = Claim.RISK
    skip_in_inactive_generate_branch = True
    message = "Arithmetic result is wider than its assignment target, causing implicit truncation"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BinaryExpressionNode, DeclaratorNode, ImplicitAnsiPortNode)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return _arithmetic_result_truncation(vnode, ctx)
