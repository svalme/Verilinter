"""One classification of an expression operand for the comparison, index and width rules.

Each rule used to decide for itself whether an operand was a constant, a bounded value or a computed one,
and the decisions disagreed. `classify_operand` answers once; a rule asks the `Operand` it gets back.
"""
from __future__ import annotations

from functools import cached_property
from typing import Sequence

from ...analysis.comparisons.comparison_sites import ComparisonOperand
from ...analysis.expressions.width_shapes import ExprShape
from ...parser.syntax import constant_integer_value, identifier_name, is_width_bounded_operand, unwrap_parentheses
from ...analysis.expressions.constant_evaluation import evaluate_constant_expression, evaluate_constant_text_expression
from ...analysis.expressions.width_estimators import natural_expression_width_and_signed
from ...vocabulary.expressions.operand_kind import OperandKind
from ...vocabulary.symbols.symbol_kind import SymbolKind
from ...caching.node_cache import MISSING, extract_module_cache, node_cache_get, node_cache_put
from ...caching.tags import cache_tag
from ...elaboration.type_origin import TypeOrigin
from ...resolvers.expression_type_resolver import FixedEstimate, TypedExpression, expression_type_resolver_of
from ..name_lookup import named_symbol

_OPERAND_CACHE_TAG = cache_tag("classified_operand", __name__)


class Operand:
    """An expression operand with its kind, folded value, and natural width and signedness.

    Width and signedness are computed on first use because many comparisons are decided from the kind alone.
    """

    def __init__(
        self,
        scope: object,
        expr: object,
        tree: object,
        kind: OperandKind,
        value: int | None,
        use_file_widths: bool = False,
        symbol: object = None,
    ) -> None:
        self._symbol = symbol
        self._use_file_widths = use_file_widths
        self._scope = scope
        self._expr = expr
        self._tree = tree
        self.kind = kind
        self.value = value  # set for LITERAL

    @cached_property
    def _typed(self) -> TypedExpression | None:
        if not self._use_file_widths:
            return None
        # an operand of a comparison: an operator expression among them is typed with its sibling's type
        return expression_type_resolver_of(self._scope).type_of(
            self._scope, self._expr, self._tree, operand_of_operator=True
        )

    @cached_property
    def _natural(self) -> tuple[int | None, bool | None]:
        typed = self._typed
        if typed is not None:
            return typed.width_and_signed
        return natural_expression_width_and_signed(self._scope, self._expr, self._tree)

    @cached_property
    def origin(self) -> TypeOrigin | None:
        """How the type of a named constant came about (written, supplied by the language, taken from its value), or
        None when the operand is not a constant or the file has no width record."""
        typed = self._typed
        return typed.origin if typed is not None else None

    @property
    def is_checkable_constant(self) -> bool:
        """A constant whose type was written or supplied by the language: its type bounds its value even through an
        override, so it can be checked like any typed operand. A constant whose type comes
        from its value has no declared range to check."""
        return self.is_constant_symbol and self.origin in (TypeOrigin.WRITTEN, TypeOrigin.LANGUAGE_DEFAULT)

    @property
    def is_fixed_constant(self) -> bool:
        """A localparam or enum member: a constant that no instance can override."""
        symbol = self._symbol
        if symbol is None or not self.is_constant_symbol:
            return False
        return bool(getattr(symbol, "is_localparam", False)) or getattr(symbol, "kind", None) is SymbolKind.ENUM_MEMBER

    @property
    def has_fixed_non_negative_value(self) -> bool:
        """A localparam or enum member whose value is known and not negative: an instance cannot change it and it
        reads the same signed or unsigned, so its declared sign changes nothing."""
        if not self.is_fixed_constant:
            return False
        value = evaluate_constant_expression(self._expr, scope=self._scope)
        return isinstance(value, int) and value >= 0

    @property
    def width(self) -> int | None:
        return self._natural[0]

    @property
    def signed(self) -> bool | None:
        return self._natural[1]

    def as_site_operand(self, shape: ExprShape | None, is_non_negative_loop_variable: bool) -> ComparisonOperand:
        """The part of a comparison site that this operand contributes: `shape` is its recorded shape."""
        return ComparisonOperand(
            shape,
            self.kind,
            self.value if self.is_literal else None,
            self.is_fixed_constant,
            is_non_negative_loop_variable,
        )

    @property
    def is_literal(self) -> bool:
        return self.kind is OperandKind.LITERAL

    @property
    def is_constant_symbol(self) -> bool:
        return self.kind is OperandKind.CONSTANT_SYMBOL

    @property
    def is_width_bounded(self) -> bool:
        return self.kind is OperandKind.WIDTH_BOUNDED


def classify_operand(
    scope: object,
    expr: object,
    tree: object = None,
    use_file_widths: bool = False,
    cache: object | None = None,
) -> Operand:
    """`use_file_widths` makes the operand's width the one slang computed for the file where the file has a
    record and the expression is self-determined; a rule opts in once its findings were read against it."""
    module_cache = extract_module_cache(cache) if cache is not None else None
    bucket: list[tuple[object, object, bool, Operand]] | None = None
    if module_cache is not None:
        cached = node_cache_get(module_cache, _OPERAND_CACHE_TAG, expr)
        if cached is MISSING:
            bucket = []
            node_cache_put(module_cache, _OPERAND_CACHE_TAG, expr, bucket)
        else:
            bucket = cached  # type: ignore[assignment]
            for sc, tr, ufw, found in bucket:
                if sc is scope and tr is tree and ufw == use_file_widths:
                    return found

    inner = unwrap_parentheses(expr)
    value = constant_integer_value(inner)
    if value is not None:
        operand = Operand(scope, expr, tree, OperandKind.LITERAL, value, use_file_widths)
    else:
        name = identifier_name(inner)
        symbol = named_symbol(scope, name)
        if symbol is not None and symbol.is_compile_time_constant:
            operand = Operand(scope, expr, tree, OperandKind.CONSTANT_SYMBOL, None, use_file_widths, symbol)
        else:
            kind = OperandKind.WIDTH_BOUNDED if is_width_bounded_operand(expr) else OperandKind.COMPUTED
            operand = Operand(scope, expr, tree, kind, None, use_file_widths)

    if bucket is not None:
        bucket.append((scope, tree, use_file_widths, operand))
    return operand


def packed_dimension_bounds(symbol: object, position: int, scope: object) -> tuple[int, int, int] | None:
    """`(lowest index, highest index, width)` of the packed dimension that the `position`-th element-bit
    selector indexes, outermost dimension first, or None when the dimension or its bounds are unknown.

    In `a[1][7:0]` on `logic [2:0][7:0] a` the first selector indexes the `[2:0]` dimension and the second
    the `[7:0]` one, so each is checked against its own bounds and not against the whole vector."""
    dimensions = getattr(symbol, "packed_dimensions", ())
    if not 0 <= position < len(dimensions):
        return None
    msb = evaluate_constant_text_expression(dimensions[position][0], scope)
    lsb = evaluate_constant_text_expression(dimensions[position][1], scope)
    if msb is None or lsb is None:
        return None
    return min(msb, lsb), max(msb, lsb), abs(msb - lsb) + 1


def selectors_into_element_bits(symbol: object, selectors: Sequence[object]) -> Sequence[object]:
    """The selectors that index the bits of one element of `symbol`.

    In `a[i][3:0]` on `logic [7:0] a [0:15]` the first selector picks an array element (an unpacked
    dimension) and only the rest index bits, so a bit-range check applies to what follows.
    """
    return selectors[len(getattr(symbol, "unpacked_dimensions", ())):]


def _written_references(target: object) -> list[object]:
    """The syntax node written for each part of an assignment target that is not itself a concatenation."""
    references: list[object] = []
    pending = [target]
    while pending:
        current = pending.pop()
        if getattr(current, "is_concatenated", False):
            pending.extend(getattr(current, "elements", ()))
            continue
        reference = getattr(current, "reference", None)
        if reference is not None:
            references.append(reference)
    return references


def target_width(target: object, scope: object, tree: object, cache: object | None = None) -> int | None:
    """The width of the written reference of an assignment: the resolver's width for it (slang knows the element of a
    typedef'd array, which the symbol's own declaration does not), else the width the target's symbol gives."""
    declared = getattr(target, "bit_width", None)
    reference = getattr(target, "reference", None)
    if reference is None or getattr(target, "is_concatenated", False):
        # a concatenated target has the sum of the declared widths of its parts, unless one of them lies where the walk
        # did not establish widths: the sum would stand for bodies nobody walked
        resolver = expression_type_resolver_of(scope, cache=cache)
        if any(resolver.is_limit_affected(part, tree) for part in _written_references(target)):
            return None
        return declared if isinstance(declared, int) else None
    width, _signed = expression_type_resolver_of(scope, cache=cache).width_and_signed(
        scope, reference, tree, FixedEstimate(declared, None)
    )
    return width if isinstance(width, int) else None
