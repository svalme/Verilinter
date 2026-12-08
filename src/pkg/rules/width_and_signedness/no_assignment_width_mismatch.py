from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import SelectShape, has_explicit_signedness_cast, element_select_index_or_range, extract_assignment_target_and_selectors, is_context_determined_expression, is_sign_neutral_expression
from ...analysis.expressions.constant_evaluation import has_only_non_negative_constant_values, evaluate_constant_text_expression
from ...analysis.expressions.width_estimators import simple_expression_width_and_signed
from ...analysis.assignments.assignment_records import assignment_target_and_rhs, compound_assignment_target_and_rhs
from ...parser.traversal.visited_once import VisitedOnce
from ...caching.node_cache import MISSING, extract_module_cache, node_cache_get, node_cache_put
from ...parser.types import (
    BinaryExpressionNode,
    DeclaratorNode,
    ImplicitAnsiPortNode,
    SyntaxNode,
)
from ...semantic.expr_type import ExprType, WidthDetermination
from ...resolvers.expression_type_resolver import expression_type_resolver_of
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..name_lookup import named_symbol
from .operand import target_width
from ...caching.tags import cache_tag

_WIDTH_MISMATCH_TAG = cache_tag("width_mismatch", __name__)

if TYPE_CHECKING:
    from ...walk.context import Context


def _check_index_selector_width_mismatch(
    selectors: list[object],
    symbol: object,
    ctx: "Context",
    tree: object,
) -> tuple[int, int] | None:
    if not selectors or symbol is None:
        return None
    scope = getattr(ctx, "scope", lambda: None)()
    if scope is None:
        return None
    unpacked_widths = list(getattr(symbol, "unpacked_dimension_widths", []))
    elaborated = expression_type_resolver_of(scope, cache=ctx).array_sizes(symbol)
    if elaborated is not None:
        # the size of the array in each instance that was elaborated, and not the one the declared default parameter
        # values give. An index too narrow for the array of some instance is reported whatever the others do (as a
        # connection is); a module the body cap left partly unwalked has no sizes that stand for all its bodies.
        if elaborated.limited:
            return None
        for sizes in sorted(elaborated.sizes):
            mismatch = _narrow_index(selectors, list(sizes), scope, tree)
            if mismatch is not None:
                return mismatch
        return None
    if not unpacked_widths and getattr(symbol, "unpacked_dimensions", None):
        for msb_txt, lsb_txt in symbol.unpacked_dimensions:
            m = None
            l = None
            try:
                m = int(msb_txt)
            except (ValueError, TypeError):
                m = evaluate_constant_text_expression(msb_txt, scope=scope)
            try:
                l = int(lsb_txt)
            except (ValueError, TypeError):
                l = evaluate_constant_text_expression(lsb_txt, scope=scope)

            if isinstance(m, int) and isinstance(l, int):
                unpacked_widths.append(abs(m - l) + 1)
            else:
                unpacked_widths.append(None)
    return _narrow_index(selectors, unpacked_widths, scope, tree)


def _narrow_index(selectors: list[object], unpacked_widths: list[int | None], scope: object, tree: object) -> tuple[int, int] | None:
    """`(bits the array needs, bits the index has)` for the first bit select whose index is too narrow for its dimension."""
    for i, sel in enumerate(selectors):
        if i < len(unpacked_widths):
            dim_w = unpacked_widths[i]
            if isinstance(dim_w, int) and dim_w > 1:
                req_bits = max(1, (dim_w - 1).bit_length())
                unwrapped = element_select_index_or_range(sel)
                if unwrapped is not None and unwrapped[0] is SelectShape.BIT:
                    idx_w, _ = simple_expression_width_and_signed(scope, unwrapped[1], tree)
                    if isinstance(idx_w, int) and idx_w < req_bits:
                        return (req_bits, idx_w)
    return None


def _check_target_selectors(target: object, ctx: "Context", tree: object) -> tuple[int, int] | None:
    pending = [target]
    seen = VisitedOnce()
    while pending:
        current = pending.pop()
        if not seen.first_time(current):
            continue
        if getattr(current, "is_concatenated", False):
            pending.extend(reversed(list(getattr(current, "elements", []))))
            continue
        lhs_sels = getattr(current, "selectors", None)
        base_sym = getattr(current, "base_symbol", None)
        if lhs_sels and base_sym:
            mismatch = _check_index_selector_width_mismatch(lhs_sels, base_sym, ctx, tree)
            if mismatch is not None:
                return mismatch
    return None


def _check_selects(node: object, scope: object, ctx: "Context", tree: object) -> tuple[int, int] | None:
    """The first index-width mismatch in `node` or below it, searching parents before children, in source order."""
    pending = [node]
    seen = VisitedOnce()
    while pending:
        current = pending.pop()
        if current is None or not seen.first_time(current):
            continue
        name, selectors = extract_assignment_target_and_selectors(current)
        if name and selectors:
            sym = named_symbol(scope, name)
            if sym is not None:
                mismatch = _check_index_selector_width_mismatch(selectors, sym, ctx, tree)
                if mismatch is not None:
                    return mismatch
        if isinstance(current, SyntaxNode):
            pending.extend(reversed([child for child in current if isinstance(child, SyntaxNode)]))
    return None


def _width_mismatch(vnode: BaseVNode, ctx: "Context") -> tuple[int, int] | None:
    """Return `(lhs_width, rhs_width)` when a simple assignment's recoverable
    right-hand-side width is known and differs from its target's declared
    width, else `None`.
    """
    module_cache = extract_module_cache(ctx)
    cache_node = getattr(vnode, "raw", vnode)
    cached = node_cache_get(module_cache, _WIDTH_MISMATCH_TAG, cache_node)
    if cached is not MISSING:
        return cached  # type: ignore[return-value]

    def _store(res: tuple[int, int] | None) -> tuple[int, int] | None:
        node_cache_put(module_cache, _WIDTH_MISMATCH_TAG, cache_node, res)
        return res

    lhs_symbol, right = assignment_target_and_rhs(ctx, vnode)
    compound = lhs_symbol is None
    if compound:
        lhs_symbol, right = compound_assignment_target_and_rhs(ctx, vnode)
    lhs_width = target_width(lhs_symbol, ctx.scope(), vnode.tree, cache=ctx) if lhs_symbol is not None else None
    if lhs_symbol is None or right is None or lhs_width is None:
        return _store(None)

    typed = expression_type_resolver_of(ctx.scope(), cache=ctx).type_of(
        ctx.scope(), right, vnode.tree, simple_expression_width_and_signed
    )
    rhs_width, rhs_signed = typed.width_and_signed
    if not isinstance(rhs_width, int):
        # no width, but a known floor (a conditional with a widthless literal arm) still loses the bits past the target
        return _store((lhs_width, typed.type.lower_bound) if typed.type.exceeds(lhs_width) else None)

    rhs_type = ExprType(rhs_width, rhs_signed, WidthDetermination.of(is_context_determined_expression(right)))
    intentional_extension = rhs_width < lhs_width and has_explicit_signedness_cast(right)
    if compound:
        # `x op= y` is `x = x op y`: a narrower `y` is extended inside the operation and nothing is lost
        return _store((lhs_width, rhs_width) if rhs_width > lhs_width else None)
    if rhs_type.differs_from(lhs_width) and not intentional_extension:
        return _store((lhs_width, rhs_width))

    # Check for index selector width mismatch in indexed array expressions
    scope = getattr(ctx, "scope", lambda: None)()
    if scope is not None:
        lhs_mismatch = _check_target_selectors(lhs_symbol, ctx, vnode.tree)
        if lhs_mismatch is not None:
            return _store(lhs_mismatch)

        rhs_mismatch = _check_selects(right, scope, ctx, vnode.tree)
        if rhs_mismatch is not None:
            return _store(rhs_mismatch)

    return _store(None)


def _signedness_mismatch(vnode: BaseVNode, ctx: "Context") -> tuple[bool, bool] | None:
    """Sign-mismatch sibling of `_width_mismatch`, same recoverability limits."""
    lhs_symbol, right = assignment_target_and_rhs(ctx, vnode)
    if lhs_symbol is None or right is None or lhs_symbol.is_signed is None:
        return None

    if has_explicit_signedness_cast(right) or is_sign_neutral_expression(right):
        return None

    rhs_signed = expression_type_resolver_of(ctx.scope(), cache=ctx).width_and_signed(
        ctx.scope(), right, vnode.tree, simple_expression_width_and_signed
    )[1]
    if rhs_signed is None:
        return None

    if bool(lhs_symbol.is_signed) != bool(rhs_signed):
        # a signed value that is a non-negative constant reads the same in an unsigned target
        if rhs_signed and not lhs_symbol.is_signed and has_only_non_negative_constant_values(right, ctx.scope()):
            return None
        return bool(lhs_symbol.is_signed), bool(rhs_signed)
    return None


class NoAssignmentWidthMismatchRule(Rule):
    code = "ASSIGNMENT_WIDTH_MISMATCH"
    needs_file_widths = True
    claim = Claim.RISK
    skip_in_inactive_generate_branch = True
    message = "Assignment right-hand side width does not match its target's declared width"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BinaryExpressionNode, DeclaratorNode, ImplicitAnsiPortNode)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return _width_mismatch(vnode, ctx) is not None


class NoAssignmentSignednessMismatchRule(Rule):
    code = "ASSIGNMENT_SIGNEDNESS_MISMATCH"
    needs_file_widths = True
    claim = Claim.RISK
    skip_in_inactive_generate_branch = True
    message = "Assignment right-hand side signedness does not match its target's declared signedness"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BinaryExpressionNode, DeclaratorNode, ImplicitAnsiPortNode)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return _signedness_mismatch(vnode, ctx) is not None


class NoAssignmentTruncationRule(Rule):
    """Narrower, direction-specific sibling of `ASSIGNMENT_WIDTH_MISMATCH`:
    fires only when the right-hand side is wider than the target, the lossy
    (data-dropping) direction of a width mismatch, as opposed to a safe
    zero/sign-extending narrower-to-wider assignment. Always co-fires with
    `ASSIGNMENT_WIDTH_MISMATCH` on the same construct -- see `overlaps_with`
    and the matching regression case in `tests/rules/overlap/test_rule_overlap_harness.py`.
    """

    code = "ASSIGNMENT_TRUNCATION"

    needs_file_widths = True
    claim = Claim.RISK
    skip_in_inactive_generate_branch = True
    message = "Assignment right-hand side is wider than its target, causing implicit truncation"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    overlaps_with = ("ASSIGNMENT_WIDTH_MISMATCH",)
    target_node_types = (BinaryExpressionNode, DeclaratorNode, ImplicitAnsiPortNode)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        widths = _width_mismatch(vnode, ctx)
        return widths is not None and widths[1] > widths[0]
