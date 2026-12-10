"""An index narrower than the unpacked array it selects from needs."""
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
from ...caching.tags import cache_tag

_INDEX_TOO_NARROW_TAG = cache_tag("array_index_too_narrow", __name__)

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


def _index_width_mismatch(vnode: BaseVNode, ctx: "Context") -> tuple[int, int] | None:
    """`(bits the array needs, bits the index has)` for the first index of an assignment's target or right side that is too
    narrow for the unpacked array it selects from, else `None`. The width of the assignment itself is Stage 2's
    (`assignment_stage2_rules.py`); this rule is the array-index check."""
    module_cache = extract_module_cache(ctx)
    cache_node = getattr(vnode, "raw", vnode)
    cached = node_cache_get(module_cache, _INDEX_TOO_NARROW_TAG, cache_node)
    if cached is not MISSING:
        return cached  # type: ignore[return-value]

    def _store(res: tuple[int, int] | None) -> tuple[int, int] | None:
        node_cache_put(module_cache, _INDEX_TOO_NARROW_TAG, cache_node, res)
        return res

    lhs_symbol, right = assignment_target_and_rhs(ctx, vnode)
    scope = getattr(ctx, "scope", lambda: None)()
    if lhs_symbol is None or right is None or scope is None:
        return _store(None)
    lhs_mismatch = _check_target_selectors(lhs_symbol, ctx, vnode.tree)
    if lhs_mismatch is not None:
        return _store(lhs_mismatch)
    return _store(_check_selects(right, scope, ctx, vnode.tree))


class ArrayIndexWidthTooNarrowRule(Rule):
    """A bit-select index of an assignment (its target or its right side) that has fewer bits than the unpacked array
    dimension it selects from needs, in some elaborated instance. The elements the index cannot reach are never read or
    written through it."""

    code = "ARRAY_INDEX_WIDTH_TOO_NARROW"
    needs_file_widths = True
    claim = Claim.RISK
    skip_in_inactive_generate_branch = True
    message = "Array index is narrower than the array dimension needs"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BinaryExpressionNode, DeclaratorNode, ImplicitAnsiPortNode)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return _index_width_mismatch(vnode, ctx) is not None
