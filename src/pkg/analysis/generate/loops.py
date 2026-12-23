"""Which values of the enclosing generate loops reach a node, and under which of them it is elaborated.

A node inside `for (genvar i = 0; i < N; i++)` exists once per value of `i`; inside an `if` or `case`
generate it exists only for the values that select its branch. `generate_bindings` lists those values,
so an index such as `a[2*i+1]` can be read as the set of indices it takes."""
from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

from ...caching.node_cache import MISSING, extract_module_cache, node_cache_get, node_cache_put
from ...caching.tags import cache_tag
from ...parser.syntax import Arithmetic, arithmetic_parts, chain_value, identifier_name, is_case_generate_node, is_if_generate_node, loop_generate_genvar_name
from ..expressions.constant_evaluation import evaluate_constant_expression, evaluate_constant_text_expression
from .branches import taken_case_item
from ...parser.syntax_kinds import (
    ADD_ASSIGNMENT_KIND,
    ASSIGNMENT_EXPRESSION_KIND,
    ELSE_CLAUSE_KIND,
    LOOP_GENERATE_KIND,
    POSTDECREMENT_EXPRESSION_KIND,
    POSTINCREMENT_EXPRESSION_KIND,
    PREDECREMENT_EXPRESSION_KIND,
    PREINCREMENT_EXPRESSION_KIND,
    SUBTRACT_ASSIGNMENT_KIND,
)
from ...parser.traversal.visited_once import VisitedOnce
from ...vocabulary.generate.limits import COMBINATION_LIMIT, ITERATION_LIMIT
from ...vocabulary.symbols.symbol_kind import SymbolKind
from ...parser.node_access import kind_of

_CHAIN_TAG = cache_tag("generate_chain", __name__)
_BINDINGS_TAG = cache_tag("generate_bindings", __name__)

Binding = dict[str, int]


@dataclass(frozen=True)
class GenerateBindings:
    """The elaborations of the generate loops around a node, and the genvars whose values could not be listed because a
    cap was reached (a loop past the iteration cap, or more bindings than the binding cap). A genvar whose bounds are not
    constants is not in `capped`: its values are unknown for another reason."""

    bindings: list[Binding] | None
    capped: frozenset[str]


class _BoundScope:
    """A scope that answers the bound names with their integer value and every other name from the wrapped scope.

    A parameter declared inside a loop body from the genvar (`localparam Cnt = i + BASE;`) has no value of its
    own where it is declared, so it is evaluated here from its initializer with the genvars bound."""

    def __init__(self, scope: object, values: Binding) -> None:
        self._scope = scope
        self._values = values
        self._resolving: set[str] = set()

    def lookup_package_member(self, package_name: str, name: str) -> object:
        lookup = getattr(self._scope, "lookup_package_member", None)
        return lookup(package_name, name) if callable(lookup) else None

    def lookup_hierarchical(self, name: str) -> object:
        if name in self._values:
            return SimpleNamespace(value=self._values[name])
        lookup = getattr(self._scope, "lookup_hierarchical", None)
        symbol = lookup(name) if callable(lookup) else getattr(self._scope, "lookup", lambda _n: None)(name)
        return self._with_bound_value(name, symbol)

    def _with_bound_value(self, name: str, symbol: object) -> object:
        """`symbol`, or a stand-in carrying its value when it is a parameter whose value depends on the bound genvars."""
        text = getattr(symbol, "initializer_text", None)
        if (
            symbol is None
            or getattr(symbol, "value", None) is not None
            or not text
            or getattr(symbol, "kind", None) is not SymbolKind.PARAMETER
            or name in self._resolving
        ):
            return symbol
        self._resolving.add(name)
        try:
            value = evaluate_constant_text_expression(text, scope=self)
        finally:
            self._resolving.discard(name)
        return SimpleNamespace(value=value) if value is not None else symbol


def _evaluate(expr: object, scope: object, binding: Binding) -> int | None:
    return evaluate_constant_expression(expr, scope=_BoundScope(scope, binding) if binding else scope)


def loop_variable(loop: object) -> str | None:
    """The loop's genvar: declared in the header (`genvar i`) or named by `identifier`."""
    declared = loop_generate_genvar_name(loop)
    if declared:
        return declared
    identifier = getattr(loop, "identifier", None)
    value = getattr(identifier, "value", None)
    return value if isinstance(value, str) and value else None


def loop_constant_step(loop: object, name: str, scope: object, outer: Binding) -> int | None:
    """The amount the genvar changes by on every iteration when that does not depend on its value (`i++`, `i--`,
    `i += c`, `i -= c`, `i = i + c`, `i = c + i`, `i = i - c`, with `c` constant under `outer`), else None."""
    step = getattr(loop, "iterationExpr", None)
    kind = kind_of(step)
    if kind in (POSTINCREMENT_EXPRESSION_KIND, PREINCREMENT_EXPRESSION_KIND):
        return 1
    if kind in (POSTDECREMENT_EXPRESSION_KIND, PREDECREMENT_EXPRESSION_KIND):
        return -1
    if kind not in (ASSIGNMENT_EXPRESSION_KIND, ADD_ASSIGNMENT_KIND, SUBTRACT_ASSIGNMENT_KIND):
        return None
    if identifier_name(getattr(step, "left", None)) != name:
        return None
    right = getattr(step, "right", None)
    if kind == ASSIGNMENT_EXPRESSION_KIND:
        parts = arithmetic_parts(right)
        if parts is None or parts[0] not in (Arithmetic.ADD, Arithmetic.SUBTRACT):
            return None
        operator, first, second = parts
        if identifier_name(first) == name:
            amount = _evaluate(second, scope, outer)
            return None if amount is None else (amount if operator is Arithmetic.ADD else -amount)
        if operator is Arithmetic.ADD and identifier_name(second) == name:
            return _evaluate(first, scope, outer)
        return None
    amount = _evaluate(right, scope, outer)
    if amount is None:
        return None
    return amount if kind == ADD_ASSIGNMENT_KIND else -amount


def generate_loop_named(raw: object, genvar: str, cache: object | None = None) -> object | None:
    """The generate loop around `raw` whose genvar is `genvar` (the innermost when several use the name), or None."""
    cache = extract_module_cache(cache) if cache is not None else None
    return next((loop for loop in _generate_chain(raw, cache)[0] if loop_variable(loop) == genvar), None)


def _next_value(loop: object, name: str, current: int, scope: object, binding: Binding) -> int | None:
    """The genvar's value after one iteration, from the loop's step expression; None if it is not understood."""
    step = getattr(loop, "iterationExpr", None)
    kind = kind_of(step)
    if kind in (POSTINCREMENT_EXPRESSION_KIND, PREINCREMENT_EXPRESSION_KIND):
        return current + 1
    if kind in (POSTDECREMENT_EXPRESSION_KIND, PREDECREMENT_EXPRESSION_KIND):
        return current - 1
    if kind in (ASSIGNMENT_EXPRESSION_KIND, ADD_ASSIGNMENT_KIND, SUBTRACT_ASSIGNMENT_KIND):
        if identifier_name(getattr(step, "left", None)) != name:
            return None
        inner = {**binding, name: current}
        right = _evaluate(getattr(step, "right", None), scope, inner)
        if right is None:
            return None
        if kind == ADD_ASSIGNMENT_KIND:
            return current + right
        if kind == SUBTRACT_ASSIGNMENT_KIND:
            return current - right
        return right
    return None


def _iteration_values(loop: object, scope: object, outer: Binding) -> tuple[list[int] | None, bool]:
    """The values of `loop_iteration_values` and whether a None is the iteration cap (and not a bound that is unknown)."""
    name = loop_variable(loop)
    if name is None:
        return None, False
    value = _evaluate(getattr(loop, "initialExpr", None), scope, outer)
    values: list[int] = []
    for _ in range(ITERATION_LIMIT):
        if value is None:
            return None, False
        inner = {**outer, name: value}
        holds = _evaluate(getattr(loop, "stopExpr", None), scope, inner)
        if holds is None:
            return None, False
        if not holds:
            return values, False
        values.append(value)
        value = _next_value(loop, name, value, scope, outer)
    return None, True


def loop_iteration_values(loop: object, scope: object, outer: Binding) -> list[int] | None:
    """The values the loop's genvar takes, in order, given the values of the genvars of the loops around
    it. None when the bounds are not constants, the step is not understood, or the loop runs past a cap."""
    return _iteration_values(loop, scope, outer)[0]


def _branch_selected(parent: object, child: object, scope: object, binding: Binding) -> bool:
    """Whether the branch of the `if` or `case` generate `parent` that contains `child` is elaborated for
    `binding`. A condition that cannot be evaluated counts as selecting it."""
    if is_if_generate_node(parent):
        condition = _evaluate(getattr(parent, "condition", None), scope, binding)
        if condition is None:
            return True
        else_clause = getattr(parent, "elseClause", None)
        if child is getattr(parent, "block", None):
            return bool(condition)
        if else_clause is not None and child is else_clause:
            return not condition
        return True
    selected = taken_case_item(parent, _BoundScope(scope, binding) if binding else scope)
    return selected is None or selected is child


_GenerateChain = tuple[tuple[object, ...], tuple[tuple[object, object], ...]]


def _generate_chain(raw: object, cache: dict[object, object] | None) -> _GenerateChain:
    """The generate loops above `raw` (innermost first) and the `if` and `case` generate constructs above it, each with
    the child on the way down to `raw`. The chain of a node is its own step up in front of its parent's, so with a cache each
    node on the way up keeps its chain and a node under a deep nest reads the chain of the first ancestor already known;
    nodes with no generate construct between them share one chain object."""

    def step(child: object, above: object, chain: _GenerateChain) -> _GenerateChain:
        if kind_of(above) == LOOP_GENERATE_KIND:
            return ((above,) + chain[0], chain[1])
        if is_if_generate_node(above) or is_case_generate_node(above):
            return (chain[0], ((above, child),) + chain[1])
        return chain

    return chain_value(raw, cache, _CHAIN_TAG, lambda _last: ((), ()), step)


def generate_bindings(raw: object, scope: object, cache: object | None = None) -> list[Binding] | None:
    """The `bindings` of `generate_binding_result` (see it)."""
    return generate_binding_result(raw, scope, cache).bindings


def generate_binding_result(raw: object, scope: object, cache: object | None = None) -> GenerateBindings:
    """The values of the enclosing generate loops for which `raw` is elaborated, one binding (genvar name to
    value) per elaboration. `[{}]` when no loop encloses it and its branches are selected; `[]` when no
    value selects its branches (it never exists); None when more than a thousand elaborations would be
    needed. A loop whose bounds cannot be evaluated leaves its genvar out of the bindings, so an
    expression that uses it evaluates to unknown.

    With a `cache` (the module cache, or a context that holds one) the bindings are kept for each chain of generate
    constructs and scope, so every write inside one generate block shares one evaluation. The list that comes back is
    shared and must not be changed. `capped` names the genvars whose values were not listed because of a cap."""
    cache = extract_module_cache(cache) if cache is not None else None
    chain = _generate_chain(raw, cache)
    kept = node_cache_get(cache, _BINDINGS_TAG, chain)
    if kept is not MISSING:
        for kept_scope, kept_bindings in kept:  # type: ignore[union-attr]
            if kept_scope is scope:
                return kept_bindings
    result = _evaluate_chain(chain, scope)
    if cache is not None:
        node_cache_put(cache, _BINDINGS_TAG, chain, (() if kept is MISSING else kept) + ((scope, result),))
    return result


def _evaluate_chain(chain: _GenerateChain, scope: object) -> GenerateBindings:
    loops, conditionals = chain[0], chain[1]
    bindings: list[Binding] = [{}]
    capped: set[str] = set()
    for loop in reversed(loops):
        extended: list[Binding] = []
        name = loop_variable(loop)
        for binding in bindings:
            values, past_cap = _iteration_values(loop, scope, binding)
            if values is None:
                # Bounds that are not constants leave this genvar unbound: an expression that uses it is
                # unknown, while the outer loops' values still count.
                extended.append(binding)
                if past_cap and name is not None:
                    capped.add(name)
                continue
            extended.extend({**binding, name: value} for value in values)  # type: ignore[dict-item]
            if len(extended) > COMBINATION_LIMIT:
                return GenerateBindings(None, frozenset(n for n in map(loop_variable, loops) if n is not None))
        bindings = extended

    selected = [
        binding
        for binding in bindings
        if all(_branch_selected(parent, branch, scope, binding) for parent, branch in conditionals)
    ]
    return GenerateBindings(selected, frozenset(capped))


def evaluate_under(expr: object, scope: object, binding: Binding) -> int | None:
    """`evaluate_constant_expression` with the genvars in `binding` bound to their values."""
    return _evaluate(expr, scope, binding)
