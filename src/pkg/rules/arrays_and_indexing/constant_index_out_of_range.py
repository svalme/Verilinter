from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import SelectShape, element_select_index_or_range, identifier_select_base_and_selectors
from ...analysis.expressions.constant_evaluation import evaluate_constant_expression
from ...parser.types import SELECT_EXPRESSION_NODE_TYPES
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..name_lookup import named_symbol
from ..rule_runner import rule_runner
from ..width_and_signedness.operand import packed_dimension_bounds, selectors_into_element_bits

if TYPE_CHECKING:
    from ...walk.context import Context


def _is_constant_index_out_of_range(vnode: BaseVNode, ctx: "Context") -> bool:
    """True when `vnode` is an `a[...]` bit-select/part-select whose constant
    index/range falls outside `a`'s declared `[bit_width-1:0]` range.

    Assumes a zero-based declared range, since `Symbol` only tracks
    `bit_width`, not the declaration's actual MSB/LSB text -- a non-zero-based
    declaration (`wire [10:5] x;`) is silently mismodeled, a known limitation.
    For an indexed part-select (`a[base +: W]` / `a[base -: W]`), only the
    width `W` alone is checked against `bit_width`; the full precise check
    that also accounts for a constant `base` is a known gap, not attempted
    in this first pass.
    """
    result = identifier_select_base_and_selectors(vnode.raw)
    if result is None:
        return False
    base_name, selectors = result

    symbol = named_symbol(ctx.scope(), base_name)
    if symbol is None or not isinstance(symbol.bit_width, int):
        return False
    # A parameter can be overridden with a value of any width, so its default does not bound a select.
    if symbol.is_compile_time_constant:
        return False
    # Selectors on unpacked dimensions pick an array element; only what follows indexes the element's bits.
    selectors = selectors_into_element_bits(symbol, selectors)
    bit_width = symbol.bit_width
    msb = getattr(symbol, "msb", None)
    lsb = getattr(symbol, "lsb", None)
    has_range = isinstance(msb, int) and isinstance(lsb, int)
    min_bound = min(msb, lsb) if has_range else 0
    max_bound = max(msb, lsb) if has_range else bit_width - 1
    has_packed_dimensions = bool(getattr(symbol, "packed_dimensions", ()))

    scope = ctx.scope()
    for position, selector in enumerate(selectors):
        unwrapped = element_select_index_or_range(selector)
        if unwrapped is None:
            continue
        shape, payload = unwrapped

        # Each selector indexes its own packed dimension, so it is checked against that dimension's bounds.
        if has_packed_dimensions:
            dimension = packed_dimension_bounds(symbol, position, scope)
            if dimension is None:
                continue
            min_bound, max_bound, bit_width = dimension

        if shape is SelectShape.BIT:
            index = evaluate_constant_expression(payload, scope=scope)
            if index is not None and (index < min_bound or index > max_bound):
                return True
        elif shape is SelectShape.SIMPLE_RANGE:
            left, right = payload
            for bound in (evaluate_constant_expression(left, scope=scope), evaluate_constant_expression(right, scope=scope)):
                if bound is not None and (bound < min_bound or bound > max_bound):
                    return True
        elif shape in (SelectShape.ASCENDING, SelectShape.DESCENDING):
            _base, width_expr = payload
            width = evaluate_constant_expression(width_expr, scope=scope)
            if width is not None and width > bit_width:
                return True

    return False


@rule_runner.register
class ConstantIndexOutOfRangeRule(Rule):
    code = "CONSTANT_INDEX_OUT_OF_RANGE"
    claim = Claim.RISK
    skip_in_inactive_generate_branch = True
    message = "Constant bit-select or part-select index is out of the signal's declared range"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = SELECT_EXPRESSION_NODE_TYPES

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return _is_constant_index_out_of_range(vnode, ctx)
