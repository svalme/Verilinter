"""The part of a variable that a write covers, from the selects and `.member` names written on its target.

What the walk does not recognise ends it and leaves a larger part of the variable, so a rule never claims two writes are apart
when it cannot tell.
"""
from ...parser.syntax import SelectShape, element_select_index_or_range, identifier_name, node_syntax_children
from ..expressions.constant_evaluation import evaluate_constant_expression
from ...parser.syntax_kinds import DOT_TOKEN_KIND, IDENTIFIER_NAME_KIND, SCOPED_NAME_KIND
from ...parser.traversal.preorder import preorder
from ...parser.traversal.visited_once import VisitedOnce
from ...semantic.write_region import CAPPED, FIELD, INDEX, NEVER, RANGE, span_step
from ..generate.affine import selector_interval
from ..generate.arm_answers import in_arm_the_compilation_skips
from ..generate.loops import evaluate_under, generate_binding_result, generate_loop_named
from ...parser.node_access import kind_of



def _selector_values(selector: object, scope: object, binding: dict[str, int]) -> tuple[str, int | None, int | None] | None:
    """`("index", v, v)` or `("range", low, high)` for one `[...]` selector under `binding`; the numbers are
    None when they cannot be evaluated. None when the selector is not a recognised shape."""
    unwrapped = element_select_index_or_range(selector)
    if unwrapped is None:
        return None
    shape, payload = unwrapped
    if shape is SelectShape.BIT:
        value = evaluate_under(payload, scope, binding)
        return (INDEX, value, value)
    left, right = payload  # type: ignore[misc]
    first = evaluate_under(left, scope, binding)
    second = evaluate_under(right, scope, binding)
    if first is None or second is None:
        return (RANGE, None, None)
    if shape is SelectShape.SIMPLE_RANGE:
        return (RANGE, min(first, second), max(first, second))
    if second <= 0:
        return (RANGE, None, None)
    if shape is SelectShape.ASCENDING:
        return (RANGE, first, first + second - 1)
    return (RANGE, first - second + 1, first)


def _capped_genvars_used(selector: object, capped: frozenset[str]) -> set[str]:
    """The genvars named by the selector whose loop ran past a cap."""
    return {
        name
        for node in preorder(selector, node_syntax_children)
        if kind_of(node) == IDENTIFIER_NAME_KIND and (name := identifier_name(node)) in capped
    }


def _capped_selector_step(
    selector: object, genvar: str, scope: object, bindings: list[dict[str, int]] | None, anchor: object, cache: object | None
) -> tuple[object, ...] | None:
    """The step for a selector that reads a genvar whose loop ran past a cap, read from the selector and the loop header
    (see `generate/affine.py`); None when they cannot be read that way."""
    loop = generate_loop_named(anchor, genvar, cache)
    if loop is None:
        return None
    intervals = [selector_interval(selector, loop, scope, binding) for binding in (bindings or [{}])]
    if any(interval is None for interval in intervals):
        return None
    return span_step(interval for interval in intervals if interval is not None)


def _selector_steps(
    selectors: object,
    scope: object,
    bindings: list[dict[str, int]] | None,
    capped: frozenset[str] = frozenset(),
    anchor: object = None,
    cache: object | None = None,
) -> list[tuple[object, ...]]:
    """One region step per `[...]` selector, in order. A selector that cannot be read still takes its
    position, so later steps stay aligned with the same dimension in another write. Under several
    generate-loop bindings a step covers every value its selector takes."""
    steps: list[tuple[object, ...]] = []
    for selector in selectors or ():
        values = [_selector_values(selector, scope, binding) for binding in (bindings or [{}])]
        if any(v is None or v[1] is None or v[2] is None for v in values):
            used = _capped_genvars_used(selector, capped) if capped else set()
            if used:
                known = _capped_selector_step(selector, next(iter(used)), scope, bindings, anchor, cache) if len(used) == 1 else None
                steps.append(known or (CAPPED,))  # a cap hid the values, and the header does not give them: the part written is not known
                continue
            kinds = {v[0] for v in values if v is not None}
            steps.append((INDEX, None) if kinds == {INDEX} else (RANGE, None, None))
            continue
        steps.append(span_step((v[1], v[2]) for v in values))  # type: ignore[union-attr,misc]
    return steps


def write_region_of_identifier(raw_identifier: object, scope: object, cache: object | None = None) -> tuple[tuple[object, ...], ...]:
    """The part of its symbol that a write through `raw_identifier` touches (see `semantic.write_region`).

    Takes the selectors on the name itself, then each `.member` and the member's own selectors while the
    name is the left side of a dotted name. Anything it does not recognise ends the walk, which leaves a
    shorter region and so a larger part of the symbol."""
    if in_arm_the_compilation_skips(raw_identifier, getattr(scope, "arm_answers", None), cache):
        return ((NEVER,),)
    resolved = generate_binding_result(raw_identifier, scope, cache)
    bindings = resolved.bindings
    if bindings is not None and not bindings:
        return ((NEVER,),)
    steps = _selector_steps(getattr(raw_identifier, "selectors", None), scope, bindings, resolved.capped, raw_identifier, cache)
    node = raw_identifier
    seen = VisitedOnce()
    while seen.first_time(node):
        parent = getattr(node, "parent", None)
        if (
            kind_of(parent) != SCOPED_NAME_KIND
            or kind_of(getattr(parent, "separator", None)) != DOT_TOKEN_KIND
            or getattr(parent, "left", None) is not node
        ):
            break
        member = getattr(parent, "right", None)
        member_name = identifier_name(member)
        if member_name is None:
            break
        steps.append((FIELD, member_name))
        steps.extend(_selector_steps(getattr(member, "selectors", None), scope, bindings, resolved.capped, raw_identifier, cache))
        node = parent
    return tuple(steps)
