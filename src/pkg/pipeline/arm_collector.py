"""Collects, during the walk of one file, whether the default parameter values elaborate each arm of each generate construct.

The walk visits every node once. A node that is a generate `if`, `case` or loop adds one entry for each of its arms (`arm_defaults`
in `analysis/generate/arm_answers.py`); any other node adds nothing. After the compilation of the set, `arm_pass.py` compares these
answers with the compilation's, so a file with an arm the two judge differently is walked again."""
from __future__ import annotations

from ..analysis.generate.arm_answers import arm_defaults
from ..analysis.generate.arms import ARM_CONSTRUCT_KINDS, arms_of_construct
from ..parser.node_access import kind_of
from ..source_keys.generate_arm import GenerateArm, arm_payload


class GenerateArmCollector:
    """The arms of one file and what the default parameter values say of each, in the order of a fixed sort."""

    def __init__(self) -> None:
        self._active: dict[GenerateArm, bool] = {}

    def observe(self, vnode: object, ctx: object) -> None:
        if kind_of(vnode.raw) not in ARM_CONSTRUCT_KINDS or not arms_of_construct(vnode.raw):
            return
        for arm, active in arm_defaults(vnode.raw, ctx.scope(), vnode.tree.sourceManager, ctx):
            self._active[arm] = self._active.get(arm, False) or active

    @property
    def defaults(self) -> dict[GenerateArm, bool]:
        return dict(self._active)

    def payloads(self) -> list[list]:
        """The entries as plain data, `[arm, active]`, sorted so the order does not depend on the walk."""
        entries = [[arm_payload(arm), active] for arm, active in self._active.items()]
        return sorted(entries, key=repr)
