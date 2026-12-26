"""The arms of generate constructs above a node, named as the compilation names them.

`elaboration/generate/arms.py` names the arm a block symbol is the body of; this module names the same arms from the syntax, so a
fact that stage 2 recorded for an arm (whether any instance elaborates it) can be read for a node found by stage 1. Both name an
arm by the key of its construct's text and its position in it (`source_keys/generate_arm.py`)."""
from __future__ import annotations

from collections.abc import Mapping

from ...parser.syntax import is_case_generate_node, is_if_generate_node, is_loop_generate_node
from ...parser.syntax_kinds import CASE_GENERATE_KIND, IF_GENERATE_KIND, LOOP_GENERATE_KIND
from ...source_keys.generate_arm import GenerateArm
from ...source_keys.keys import source_key
from .chain import branch_links, generate_chain


def _arm_number(construct: object, branch: object) -> int | None:
    """The position of `branch`, the child of `construct` on the way down to a node, among the arms of the construct. None for
    the `else` that holds another `if` (an `else if`): the compiler makes blocks for the arms of the inner `if` and none for it."""
    if is_if_generate_node(construct):
        if branch is getattr(construct, "block", None):
            return 0
        if is_if_generate_node(getattr(branch, "clause", None)):
            return None
        return 1
    for index, item in enumerate(getattr(construct, "items", None) or ()):
        if item is branch:
            return index
    return None


# The syntax kinds of the nodes `arms_of_construct` can give arms for; a node of any other kind has none, so a caller that sees
# every node of a walk reads the kind once and asks only here.
ARM_CONSTRUCT_KINDS = frozenset({IF_GENERATE_KIND, CASE_GENERATE_KIND, LOOP_GENERATE_KIND})


def arms_of_construct(construct: object) -> list[tuple[int, object]]:
    """The arms of a generate `if`, `case` or loop as (arm number, the node that holds it), numbered as `_arm_number` numbers them.
    An `else` that holds another `if` is left out; anything else gives none."""
    if is_if_generate_node(construct):
        arms: list[tuple[int, object]] = []
        block = getattr(construct, "block", None)
        if block is not None:
            arms.append((0, block))
        clause = getattr(construct, "elseClause", None)
        if clause is not None and not is_if_generate_node(getattr(clause, "clause", None)):
            arms.append((1, clause))
        return arms
    if is_loop_generate_node(construct):
        block = getattr(construct, "block", None)
        return [] if block is None else [(0, block)]
    if is_case_generate_node(construct):
        return list(enumerate(getattr(construct, "items", None) or ()))
    return []


def generate_arms_above(raw: object, manager: object, cache: object | None = None) -> tuple[GenerateArm | None, ...]:
    """The arm of each generate loop, `if` and `case` that `raw` sits in, loops first, innermost first. An entry is None where the
    construct's text has no key (a construct written by two macros): nothing can be said about that arm. An `else` that holds
    another `if` is left out."""
    chain = generate_chain(raw, cache)
    arms: list[GenerateArm | None] = []
    for loop in chain.loops:
        key = source_key(manager, loop.sourceRange)
        arms.append(None if key is None else GenerateArm(key, 0))
    for link in branch_links(chain):
        number = _arm_number(link.construct, link.branch)
        if number is None:
            continue
        key = source_key(manager, link.construct.sourceRange)
        arms.append(None if key is None else GenerateArm(key, number))
    return tuple(arms)


def elaborated_by_arms(arms: tuple[GenerateArm | None, ...], elaborated: Mapping[GenerateArm, bool]) -> bool | None:
    """Whether the compilation elaborates what sits in `arms`, or None when it cannot say: the instance is in no generate construct,
    an arm has no key, or an arm has no entry in `elaborated`. An arm the compiler elaborates is one in which every arm above it is
    elaborated too, so the arms of a node are all elaborated exactly when some combination elaborates the node."""
    if not arms or None in arms or any(arm not in elaborated for arm in arms):
        return None
    return all(elaborated[arm] for arm in arms)
