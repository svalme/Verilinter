from dataclasses import dataclass

from ..syntax_kinds import (
    CONCATENATION_EXPRESSION_KIND,
    DOT_TOKEN_KIND,
    NONBLOCKING_ASSIGNMENT_KIND,
    SCOPED_NAME_KIND,
    SHIFT_ASSIGNMENT_KINDS,
    CONDITIONAL_EXPRESSION_KIND,
)
from ..traversal.visited_once import VisitedOnce
from ..types import SyntaxNode, ProceduralBlockNode
from .access import (
    assignment_left,
    assignment_right,
)
from .enclosing_constructs import enclosing_continuous_assign, enclosing_procedural_block
from .declarators import declarator_has_initializer, declarator_initializer_expression, declarator_is_parameter, declarator_name
from .node_kind_checks import is_assignment_expression, is_read_write_assignment_expression
from ...caching.node_cache import MISSING, extract_module_cache, node_cache_get, node_cache_put
from ...caching.tags import cache_tag
from .shapes import extract_assignment_target_and_selectors
from .write_regions import write_region_of_identifier
from .literals import is_all_wildcard_text
from ..traversal.preorder import preorder
from .procedural.syntax_walks import syntax_children

_RECORD_CACHE_TAG = cache_tag("assignment_record", __name__)


def driver_id_of(driver_block: object) -> str:
    """The id a use event records for the procedural block or continuous assign that owns a write."""
    location = driver_block.location  # type: ignore[attr-defined]
    return f"{driver_block.kind}:{location.get('file', '')}:{location['line']}:{location['col']}"  # type: ignore[attr-defined]


def statement_id_of(location: dict) -> str:
    """The id a use event and an assignment record give the statement at `location`."""
    return f"stmt:{location.get('file', '')}:{location['line']}:{location['col']}"


def _base_reference(raw: object) -> object:
    """The leftmost name of a dotted reference: `t[1]` for `t[1].b[2]`, the node itself otherwise."""
    seen = VisitedOnce()
    while (
        getattr(raw, "kind", None) == SCOPED_NAME_KIND
        and getattr(getattr(raw, "separator", None), "kind", None) == DOT_TOKEN_KIND
        and seen.first_time(raw)
    ):
        raw = getattr(raw, "left", None)
    return raw


def assignment_kind_of(raw: object, continuous: bool = False):
    """The `AssignmentKind` of an assignment expression node, or None for any other node. A compound
    form (`x += y`) is its own kind; `continuous` says the assignment sits in a continuous assign."""
    from ...semantic.models.assignment_record import AssignmentKind

    if not is_assignment_expression(raw):
        return None
    if is_read_write_assignment_expression(raw):
        return AssignmentKind.COMPOUND
    if getattr(raw, "kind", None) == NONBLOCKING_ASSIGNMENT_KIND:
        return AssignmentKind.NONBLOCKING
    return AssignmentKind.CONTINUOUS if continuous else AssignmentKind.BLOCKING


def target_leaves(left: object) -> tuple:
    """The written references of a left-hand side as syntax nodes, in source order: the node itself,
    or each member of a concatenation. Parentheses are removed."""
    from ..syntax_queries import unwrap_parentheses

    found: list = []
    pending = [left]
    seen = VisitedOnce()
    while pending:
        node = unwrap_parentheses(pending.pop())
        if getattr(node, "kind", None) != CONCATENATION_EXPRESSION_KIND:
            found.append(node)
        elif seen.first_time(node):
            members = [member for member in getattr(node, "expressions", None) or () if isinstance(member, SyntaxNode)]
            pending.extend(reversed(members))
    return tuple(found)


@dataclass(frozen=True)
class AssignmentView:
    """An assignment expression read from its syntax alone: no scope, so it can be built where a rule
    has only a node (a module-wide scan, a block's trigger search). `AssignmentRecord` adds the resolved
    symbols, driver and statement; both take their kind, left-hand side, right-hand side and written
    references from here, so they cannot disagree."""

    node: object
    kind: object
    left: object
    rhs: object
    leaves: tuple

    @property
    def target_names(self) -> tuple[str, ...]:
        """The name written by each reference of the left-hand side (a concatenation gives each member)."""
        from ..syntax_queries import identifier_name

        return tuple(name for name in (identifier_name(leaf) for leaf in self.leaves) if name is not None)


def assignment_view(raw: object, continuous: bool = False) -> AssignmentView | None:
    """The `AssignmentView` of an assignment expression node, or None for any other node or an
    assignment with no left or right side."""
    left, rhs = assignment_left(raw), assignment_right(raw)
    if left is None or rhs is None:
        return None
    return AssignmentView(
        node=raw,
        kind=assignment_kind_of(raw, continuous=continuous),
        left=left,
        rhs=rhs,
        leaves=target_leaves(left),
    )


def assignment_target_names(raw: object) -> tuple[str, ...]:
    """The names written by an assignment expression; empty for any other node."""
    view = assignment_view(raw)
    return view.target_names if view is not None else ()


def _lookup(scope: object, name: str) -> object | None:
    lookup_hierarchical = getattr(scope, "lookup_hierarchical", None)
    return lookup_hierarchical(name) if callable(lookup_hierarchical) else getattr(scope, "lookup", lambda _n: None)(name)


def _leaf_target(raw: object, scope: object, cache: object | None = None):
    from ...semantic.models.assignment_target import AssignmentTarget
    from ..syntax_queries import compute_sliced_width

    base = _base_reference(raw)
    name, selectors = extract_assignment_target_and_selectors(base)
    symbol = _lookup(scope, name) if name is not None and scope is not None else None
    through_member = base is not raw
    is_sliced = bool(selectors) or through_member
    slice_width = None
    if symbol is not None and selectors and not through_member:
        slice_width = compute_sliced_width(symbol, selectors, scope=scope)
    return AssignmentTarget(
        base_symbol=symbol,
        slice_width=slice_width,
        is_sliced=is_sliced,
        selectors=selectors,
        reference=raw,
        write_region=write_region_of_identifier(base, scope, cache) if symbol is not None else (),
    )


def assignment_targets(raw: object, scope: object, cache: object | None = None) -> tuple:
    """One `AssignmentTarget` per written reference of a left-hand side, in source order."""
    return tuple(_leaf_target(leaf, scope, cache) for leaf in target_leaves(raw))


def _build_record(ctx: object, vnode: object):
    from ...semantic.models.assignment_record import AssignmentKind, AssignmentRecord

    raw = getattr(vnode, "raw", None)
    location = getattr(vnode, "location", None)
    scope = getattr(ctx, "scope", lambda: None)()
    if raw is None or location is None or scope is None:
        return None

    if is_assignment_expression(raw):
        view = assignment_view(raw, continuous=enclosing_continuous_assign(ctx) is not None)
        if view is None:
            return None
        kind, right = view.kind, view.rhs
        targets = tuple(_leaf_target(leaf, scope, ctx) for leaf in view.leaves)
    elif declarator_has_initializer(raw) and not declarator_is_parameter(ctx):
        name = declarator_name(raw)
        right = declarator_initializer_expression(raw)
        if name is None or right is None:
            return None
        symbol = _lookup(scope, name)
        from ...semantic.models.assignment_target import AssignmentTarget

        kind = AssignmentKind.INITIALIZER
        targets = (AssignmentTarget(base_symbol=symbol),)
    else:
        return None

    driver = enclosing_procedural_block(ctx) or enclosing_continuous_assign(ctx)
    return AssignmentRecord(
        node=raw,
        kind=kind,
        targets=targets,
        rhs=right,
        driver_id=driver_id_of(driver) if driver is not None else None,
        driver_location=driver.location if driver is not None else None,
        statement_id=statement_id_of(location),
        location=location,
    )


def assignment_record(ctx: object, vnode: object):
    """The `AssignmentRecord` for an assignment expression, a continuous assign's assignment or a
    declarator with an initializer; None for any other node. Built once per node and kept in the
    module cache, so every rule that asks gets the same answer."""
    raw = getattr(vnode, "raw", None)
    cache = extract_module_cache(ctx)
    cached = node_cache_get(cache, _RECORD_CACHE_TAG, raw)
    if cached is not MISSING:
        return cached
    record = _build_record(ctx, vnode)
    node_cache_put(cache, _RECORD_CACHE_TAG, raw, record)
    return record


def assignment_target_and_rhs(ctx: object, vnode: object):
    """`(target, rhs)` of a plain assignment for the width and signedness rules, read from the record:
    the written value as one `AssignmentTarget` and the right-hand side node. `(None, None)` for a node
    that is not an assignment, a compound assignment (its right-hand side is not the value transferred),
    or a target that cannot be sized."""
    from ...semantic.models.assignment_record import AssignmentKind

    record = assignment_record(ctx, vnode)
    if record is None or record.kind == AssignmentKind.COMPOUND or record.rhs is None:
        return None, None
    target = record.combined_target()
    return (target, record.rhs) if target is not None else (None, None)


def compound_assignment_target_and_rhs(ctx: object, vnode: object):
    """`(target, rhs)` of a compound assignment `x op= y` whose operator sizes `y` with `x` (`+ - * / % & | ^`,
    The language defines `x op= y` as `x = x op y`, so both operands take the wider width and a wider `y`
    is truncated on the way back into `x`). `(None, None)` for any other node, for a shift (the amount is
    self-determined, the result is the width of `x`), and for a target that cannot be sized."""
    from ...semantic.models.assignment_record import AssignmentKind

    record = assignment_record(ctx, vnode)
    if record is None or record.kind != AssignmentKind.COMPOUND or record.rhs is None:
        return None, None
    if getattr(record.node, "kind", None) in SHIFT_ASSIGNMENT_KINDS:
        return None, None
    target = record.combined_target()
    return (target, record.rhs) if target is not None else (None, None)


def is_tristate_continuous_assign(raw: object) -> bool:
    """True if `raw` (a ContinuousAssignSyntax, the same node
    `enclosing_continuous_assign`/`is_continuous_assign` return/check) contains
    a sub-assignment whose right-hand side is a ternary with a fully
    high-impedance (`z`-only) branch -- the classic tri-state driver-enable
    pattern (`assign bus = enable ? value : 'bz;`, or the reversed form).
    """
    assignments = getattr(raw, "assignments", None)
    if not assignments:
        return False

    for assignment in assignments:
        rhs = getattr(assignment, "right", None)
        if getattr(rhs, "kind", None) != CONDITIONAL_EXPRESSION_KIND:
            continue
        left = getattr(rhs, "left", None)
        right = getattr(rhs, "right", None)
        if is_all_wildcard_text(left, "z") or is_all_wildcard_text(right, "z"):
            return True
    return False


def statement_assigns_register(raw: object, register_name: str) -> bool:
    if raw is None:
        return False
    return any(
        getattr(node, "kind", None) == NONBLOCKING_ASSIGNMENT_KIND and register_name in assignment_target_names(node)
        for node in preorder(raw, _same_block_children)
    )


def _same_block_children(node: object) -> list[SyntaxNode]:
    """The syntax children of `node` that belong to the procedural block it is in."""
    return [child for child in syntax_children(node) if not isinstance(child, ProceduralBlockNode)]
