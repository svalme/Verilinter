"""What the compilation says of the generate arms of a file, as the walk of that file reads it.

A file is walked from the default values of its parameters. When the compilation of the whole set elaborates an arm the other way
(`pipeline/arm_pass.py`), the walk is run again with the compilation's answer for the arms that differ. The answer is kept on the
scopes of the walk (`Scope.arm_answers`), so a write inside an arm the compilation does not elaborate can be left out where the
write is recorded. Nothing is kept for a file that needs no change, so the check costs a read of one attribute."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from ...source_keys.generate_arm import GenerateArm
from ...source_keys.keys import source_key
from .arms import arms_of_construct, generate_arms_above
from .loops import generate_binding_result


@dataclass(frozen=True)
class ArmAnswers:
    """The compilation's answer for some generate arms of the file being walked (an arm to whether it is elaborated), and the
    source manager that names the arms of the file."""

    manager: object
    elaborated: Mapping[GenerateArm, bool]


def in_arm_the_compilation_skips(raw: object, answers: ArmAnswers | None, cache: object | None = None) -> bool:
    """Whether the compilation does not elaborate an arm of a generate construct above `raw`, so that what `raw` writes does not
    happen in the design. False when there is no answer, and for an arm the answers do not name."""
    if answers is None:
        return False
    return any(answers.elaborated.get(arm) is False for arm in generate_arms_above(raw, answers.manager, cache) if arm is not None)


def arm_defaults(construct: object, scope: object, manager: object, cache: object | None = None) -> list[tuple[GenerateArm, bool]]:
    """For each arm of `construct` (a generate `if`, `case` or loop; nothing for any other node), whether the default parameter values
    elaborate it: some value of the loops around it reaches it through branches they select. An arm whose answer was not worked
    out (more than a thousand elaborations) is left out. Nothing for a construct whose text has no key."""
    arms = arms_of_construct(construct)
    if not arms:
        return []
    key = source_key(manager, construct.sourceRange)
    if key is None:
        return []
    found: list[tuple[GenerateArm, bool]] = []
    for number, node in arms:
        bindings = generate_binding_result(node, scope, cache).bindings
        if bindings is not None:
            found.append((GenerateArm(key, number), bool(bindings)))
    return found
