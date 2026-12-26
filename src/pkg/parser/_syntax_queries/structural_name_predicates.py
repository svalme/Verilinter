"""Whether an identifier names a signal or only fills a structural position: the target of a bind or a defparam, a subroutine prototype name, a type reference, a callee and similar."""
from collections.abc import Callable

from ..syntax_kinds import (
    ASSIGNMENT_PATTERN_ITEM_KIND,
    BIND_DIRECTIVE_KIND,
    COVER_CROSS_KIND,
    DEFPARAM_ASSIGNMENT_KIND,
    DISABLE_STATEMENT_KIND,
    EXPRESSION_STATEMENT_KIND,
    EXTENDS_CLAUSE_KIND,
    FUNCTION_PROTOTYPE_KIND,
    INVOCATION_EXPRESSION_KIND,
    NAMED_TYPE_KIND,
    SCOPED_NAME_KIND,
)
from ..traversal.visited_once import VisitedOnce
from ..types import SyntaxNode
from .call_context import call_context
from .package_scoping import is_member_selector, is_scoped_name_qualifier
from .shared import identifier_name
from ..node_access import kind_of


def is_bind_directive_target(raw: object) -> bool:
    """True if `raw` is the target-module-name identifier of a `bind` directive.

    That identifier names a module/scope, not a variable, so it must not be treated
    as an ordinary identifier read (which would otherwise register it as an implicit net).
    """
    parent = getattr(raw, "parent", None)
    if kind_of(parent) != BIND_DIRECTIVE_KIND:
        return False
    return getattr(parent, "target", None) is raw


def is_subroutine_prototype_name(raw: object) -> bool:
    """True if `raw` is the declared name of a task/function prototype
    (`FunctionPrototypeSyntax.name`, shared by both `TaskDeclarationSyntax` and
    `FunctionDeclarationSyntax` -- pyslang uses one prototype node for both).

    That identifier declares the subroutine's name, not a variable read, so it must
    not be treated as an ordinary identifier reference (which would otherwise
    register it as an implicit net).
    """
    parent = getattr(raw, "parent", None)
    if kind_of(parent) != FUNCTION_PROTOTYPE_KIND:
        return False
    return getattr(parent, "name", None) is raw


def _is_scoped_name_target(raw: object, owner_kind: object, field: str = "name") -> bool:
    """Walk up through any chain of `ScopedNameSyntax` segments (`a.b.c`) from `raw`
    and return True if the outermost segment is the `field` field of a node whose
    kind is `owner_kind`. Shared by defparam-target and similar hierarchical-path
    checks below. `field` defaults to `"name"`, the common case; pass e.g.
    `field="left"` for owners (like `InvocationExpressionSyntax`) that use a
    different field name for the name/path in this position."""
    if not isinstance(raw, SyntaxNode):
        return False
    node = getattr(raw, "parent", None)
    if kind_of(node) != SCOPED_NAME_KIND:  # not a segment of a path: no chain to climb, so no record of visited nodes
        return kind_of(node) == owner_kind and getattr(node, field, None) is raw
    seen = VisitedOnce()
    while node is not None and kind_of(node) == SCOPED_NAME_KIND and seen.first_time(node):
        parent = getattr(node, "parent", None)
        if kind_of(parent) == owner_kind and getattr(parent, field, None) is node:
            return True
        node = parent
    return kind_of(node) == owner_kind and getattr(node, field, None) is raw


def is_defparam_target(raw: object) -> bool:
    """True if `raw` is (or is a `ScopedNameSyntax` segment of) the hierarchical
    target of a `defparam` assignment (`defparam a.b.c = ...;`).

    That identifier chain names a hierarchical parameter-override path, not a
    variable read, so it must not be treated as an ordinary identifier reference
    (which would otherwise register the trailing segment as an implicit net).
    """
    return _is_scoped_name_target(raw, DEFPARAM_ASSIGNMENT_KIND)


def is_disable_statement_target(raw: object) -> bool:
    """True if `raw` is (or is a `ScopedNameSyntax` segment of) the block/task
    label named by a `disable` statement (`disable blk;` / `disable pkg::blk;`).

    That identifier names a structural label, not a variable read, so it must not
    be treated as an ordinary identifier reference.
    """
    return _is_scoped_name_target(raw, DISABLE_STATEMENT_KIND)


def is_named_type_reference(raw: object) -> bool:
    """True if `raw` is (or is a `ScopedNameSyntax` segment of) the type name in a
    `NamedTypeSyntax` (a plain typedef'd type `my_t v;`, or a package-scoped type
    `pkg::my_t v;`).

    That identifier names a type, not a variable, so it must not be treated as an
    ordinary identifier reference -- unlike the other structural-name cases here,
    this one is not gated behind any already-banned construct, so it can misfire
    on completely ordinary, rule-compliant RTL using a typedef.
    """
    return _is_scoped_name_target(raw, NAMED_TYPE_KIND)


def is_invocation_callee(raw: object) -> bool:
    """True if `raw` is (or is a `ScopedNameSyntax` segment of) the callee name of
    a function/task/`let` call (`InvocationExpressionSyntax.left`, e.g. `f(1, 2)`
    or `pkg::f(1, 2)`).

    That identifier names the thing being called, not a variable being read, so it
    must not be treated as an ordinary identifier reference. Companion to
    `is_subroutine_prototype_name`, which only covers the *declaration* name --
    without this, calling any subroutine (including a DPI import, which has no
    banning rule at all) produces a false implicit net at the call site.
    """
    return _is_scoped_name_target(raw, INVOCATION_EXPRESSION_KIND, field="left")


def is_bare_subroutine_call_statement(raw: object) -> bool:
    """True if `raw` is a whole expression statement (`spi_action;`).

    A lone name used as a statement can only call a task or void function that takes no arguments.
    """
    parent = getattr(raw, "parent", None)
    return kind_of(parent) == EXPRESSION_STATEMENT_KIND and getattr(parent, "expr", None) is raw


def is_cover_cross_item(raw: object) -> bool:
    """True if `raw` is one of the coverpoint-label arguments of a `cross`
    statement (`CoverCrossSyntax.items`, e.g. `cpx`/`cpy` in `crs: cross cpx, cpy;`).

    Those identifiers name previously-declared coverpoint labels, not variables.
    """
    return kind_of(getattr(raw, "parent", None)) == COVER_CROSS_KIND


def is_extends_clause_base_name(raw: object) -> bool:
    """True if `raw` is (or is a `ScopedNameSyntax` segment of) the base-class name
    in a class `extends` clause (`class C extends Base;` / `class C extends pkg::Base;`).

    That identifier names a class, not a variable.
    """
    return _is_scoped_name_target(raw, EXTENDS_CLAUSE_KIND, field="baseName")


TYPE_QUERY_SYSTEM_FUNCTIONS = {
    "$bits",
    "$dimensions",
    "$unpacked_dimensions",
    "$left",
    "$right",
    "$low",
    "$high",
    "$increment",
    "$size",
}


def is_type_query_argument(raw: object, cache: object | None = None) -> bool:
    """True if `raw` is an identifier argument inside an elaboration type-query
    system function call (`$bits`, `$dimensions`, `$size`, etc.).

    These IEEE 1800 functions evaluate properties of types or array dimensions at
    compile/elaboration time, not runtime signal values. Treating them as runtime reads
    causes false `READ_BEFORE_WRITE` warnings when output ports or signals driven later
    in the module are referenced inside `$bits(...)` (e.g. `NumBufferBits = $bits({..., sig, ...})`).
    """
    if not isinstance(raw, SyntaxNode):
        return False

    _argument, invocation = call_context(raw, cache)
    if invocation is None:
        return False
    left = getattr(invocation, "left", None)
    sys_ident = getattr(left, "systemIdentifier", None)
    callee_name = getattr(sys_ident, "valueText", None)
    if not callee_name:

        callee_name = identifier_name(left)
    return callee_name in TYPE_QUERY_SYSTEM_FUNCTIONS


# The kinds of parent node under which each structural-name predicate can say yes: every one of them reads the parent of the identifier
# (a chain of `a.b.c` or `pkg::name` segments counts as the scoped-name kind) and answers no under any other kind. A predicate
# that is not listed here, as one given to the filter by a caller, is tried for every identifier. `is_type_query_argument` is
# not listed: it asks about the call around the identifier, at any depth.
PREDICATE_PARENT_KINDS: dict[Callable[..., bool], frozenset[object]] = {
    is_bind_directive_target: frozenset({BIND_DIRECTIVE_KIND}),
    is_subroutine_prototype_name: frozenset({FUNCTION_PROTOTYPE_KIND}),
    is_defparam_target: frozenset({SCOPED_NAME_KIND, DEFPARAM_ASSIGNMENT_KIND}),
    is_disable_statement_target: frozenset({SCOPED_NAME_KIND, DISABLE_STATEMENT_KIND}),
    is_named_type_reference: frozenset({SCOPED_NAME_KIND, NAMED_TYPE_KIND}),
    is_invocation_callee: frozenset({SCOPED_NAME_KIND, INVOCATION_EXPRESSION_KIND}),
    is_bare_subroutine_call_statement: frozenset({EXPRESSION_STATEMENT_KIND}),
    is_cover_cross_item: frozenset({COVER_CROSS_KIND}),
    is_extends_clause_base_name: frozenset({SCOPED_NAME_KIND, EXTENDS_CLAUSE_KIND}),
    is_scoped_name_qualifier: frozenset({SCOPED_NAME_KIND}),
    is_member_selector: frozenset({SCOPED_NAME_KIND, ASSIGNMENT_PATTERN_ITEM_KIND}),
}
