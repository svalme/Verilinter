"""Which widths the body cap leaves unestablished.

The walk covers a bounded number of distinct parameter assignments of a module (`_MAX_BODIES_PER_MODULE`). Past the
bound the widths it recorded are true for the bodies it walked and say nothing of the others, and nothing may
substitute a guess for them. A width is **limit-affected** when establishing it depends on walk work the cap skipped:

- an expression of a definition that reached the cap, or of one that takes a width-affecting parameter value from
  it (`ParameterFlow.limit_reach`), or of one that was never walked because only a skipped body reached it;
- a connection inside such a definition that no walked body recorded.

An expression of such a definition is still established when its width cannot depend on any parameter (`parameter_free`:
literals, and names whose declared type names nothing): the record keeps those spans in `parameter_free`, found by
reading the first body walked of the definition. A width the walk did record stays in the record whatever its mark: the
mark says it may be incomplete, and a reader that needs a single answer does not take it.

This module holds the data and the question; the walk that fills it is in `width_walker.py`."""
from __future__ import annotations

import pyslang as sl

SpanKey = tuple[str, int, int]
ExpressionKey = tuple[SpanKey, bool]

_PARAMETER_FREE_KINDS = frozenset(
    {
        sl.ExpressionKind.IntegerLiteral,
        sl.ExpressionKind.UnbasedUnsizedIntegerLiteral,
        sl.ExpressionKind.StringLiteral,
        sl.ExpressionKind.UnaryOp,
        sl.ExpressionKind.BinaryOp,
        sl.ExpressionKind.ConditionalOp,
        sl.ExpressionKind.ElementSelect,
        sl.ExpressionKind.RangeSelect,
        sl.ExpressionKind.MemberAccess,
        sl.ExpressionKind.Concatenation,
        sl.ExpressionKind.Replication,
        sl.ExpressionKind.Assignment,
        sl.ExpressionKind.NamedValue,
        sl.ExpressionKind.Conversion,
    }
)
_FIXED_SYMBOL_KINDS = frozenset(
    {sl.SymbolKind.Variable, sl.SymbolKind.Net, sl.SymbolKind.FormalArgument}
)


class LimitEffects:
    """The definitions whose recorded widths the cap left incomplete, by source extent and by name, and the
    expressions among them whose width cannot depend on a parameter."""

    def __init__(self) -> None:
        self._extents: dict[str, list[tuple[int, int]]] = {}  # normalized path -> (start, end) offsets of each definition
        self._modules: set[str] = set()
        self._parameter_free: set[ExpressionKey] = set()

    def __bool__(self) -> bool:
        return bool(self._modules)

    def without_parameter_free(self) -> "LimitEffects":
        """The same affected definitions and none of the expressions marked parameter-free."""
        kept = LimitEffects()
        kept._extents = self._extents
        kept._modules = self._modules
        return kept

    def add_affected(self, name: str, path: str, start: int, end: int) -> None:
        self._modules.add(name)
        extent = (start, end)
        extents = self._extents.setdefault(path, [])
        if extent not in extents:
            extents.append(extent)

    def add_parameter_free(self, key: ExpressionKey) -> None:
        self._parameter_free.add(key)

    def affects_module(self, name: str | None) -> bool:
        """A connection inside module `name` was established, in part, by walk work the cap skipped."""
        return bool(name) and name in self._modules

    def encloses(self, span: SpanKey) -> bool:
        """The span lies in a definition whose recorded widths the cap left incomplete."""
        path, start, end = span
        return any(first <= start and end <= last for first, last in self._extents.get(path, ()))

    def affects_expression(self, key: ExpressionKey, span: SpanKey) -> bool:
        """The expression at `span` lies in an affected definition and may have a width the walk did not establish."""
        return self.encloses(span) and key not in self._parameter_free

    def to_payload(self) -> dict:
        return {
            "extents": [[path, start, end] for path in sorted(self._extents) for start, end in sorted(self._extents[path])],
            "modules": sorted(self._modules),
            "parameter_free": sorted([list(span), is_name] for (span, is_name) in self._parameter_free),
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "LimitEffects":
        effects = cls()
        effects._modules = {str(name) for name in payload["modules"]}
        for path, start, end in payload["extents"]:
            effects._extents.setdefault(str(path), []).append((int(start), int(end)))
        effects._parameter_free = {
            ((str(span[0]), int(span[1]), int(span[2])), bool(is_name)) for span, is_name in payload["parameter_free"]
        }
        return effects


def names_something(syntax: object) -> bool:
    """True when the syntax holds an identifier anywhere below it (a parameter, a type name, a call)."""
    pending = [syntax] if isinstance(syntax, sl.SyntaxNode) else []
    while pending:
        node = pending.pop()
        if node.kind == sl.SyntaxKind.IdentifierName:
            return True
        pending.extend(child for child in node if isinstance(child, sl.SyntaxNode))
    return False


def _has_fixed_type(symbol: object) -> bool:
    """A variable, net or argument whose declared type and dimensions name nothing: its width is the same under every
    parameter assignment."""
    if symbol.kind not in _FIXED_SYMBOL_KINDS:
        return False
    declared = getattr(symbol, "declaredType", None)
    type_syntax = getattr(declared, "typeSyntax", None)
    if type_syntax is None or names_something(type_syntax):
        return False
    return not names_something(getattr(getattr(symbol, "syntax", None), "dimensions", None))


def parameter_free(expression: object) -> bool:
    """True when the width of the expression cannot depend on a parameter: it is built only from literals, operators,
    selects with literal bounds, and names whose declared type names nothing. A call, a parameter or a genvar, a
    hierarchical name, an explicit cast and a name with a written type that names anything are not."""
    ok = [True]

    def check_expression(node: object) -> object:
        if not isinstance(node, sl.Expression):
            return None
        kind = node.kind
        free = kind in _PARAMETER_FREE_KINDS
        if free and kind == sl.ExpressionKind.NamedValue:
            free = _has_fixed_type(node.symbol)
        elif free and kind == sl.ExpressionKind.Conversion:
            free = node.conversionKind != sl.ConversionKind.Explicit
        if not free:
            ok[0] = False
            return sl.VisitAction.Interrupt
        return None

    expression.visit(check_expression)
    return ok[0]
