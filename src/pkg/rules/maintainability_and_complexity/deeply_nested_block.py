from typing import TYPE_CHECKING, Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import (
    chain_head_of_branch_block,
    is_block_statement,
    is_later_branch_block_of_chain,
    node_location,
    procedural_nesting_depth,
)
from ...parser.types import BlockStatementNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule

if TYPE_CHECKING:
    from ...walk.context import Context

_MAX_NESTING_DEPTH = 4


class DeeplyNestedBlockRule(Rule):
    """Flags a `begin...end` block whose nesting (via begin/end, `if`, and
    `case` ancestors within one procedural block) first crosses
    `_MAX_NESTING_DEPTH`. Deliberately fires only on the block that first
    crosses the threshold, not every deeper block nested inside it too --
    avoids cascading duplicate noise on one over-nested region. Loop
    statements (`for`/`while`/`repeat`/`forever`) are not counted toward
    depth. The branches of an `if ... else if ... else` chain sit at the same
    level and are one decision, so the first branch that is a block stands for
    the chain and its later branch blocks are not reported again. The finding
    is placed on the chain's first `if`, where the whole decision can be read.
    """

    code = "DEEPLY_NESTED_BLOCK"
    claim = Claim.CONVENTION
    message = f"Procedural block/conditional/case nesting exceeds {_MAX_NESTING_DEPTH} levels; consider refactoring"
    category = RuleCategory.RTL_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BlockStatementNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if not is_block_statement(vnode.raw):
            return False
        if procedural_nesting_depth(ctx) + 1 != _MAX_NESTING_DEPTH + 1:
            return False
        return not is_later_branch_block_of_chain(vnode.raw, cache=ctx)

    def report(self, vnode: BaseVNode) -> dict[str, Any]:
        return self._report(vnode, None)

    def report_in(self, vnode: BaseVNode, ctx: "Context") -> dict[str, Any]:
        return self._report(vnode, ctx)

    def _report(self, vnode: BaseVNode, cache: "Context | None") -> dict[str, Any]:
        head = chain_head_of_branch_block(vnode.raw, cache=cache)
        location = node_location(head, vnode.tree) if head is not None else None
        return self.report_at(location or vnode.location or {})
