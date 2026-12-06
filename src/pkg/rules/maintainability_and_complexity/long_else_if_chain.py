from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import else_if_chain_position
from ...parser.types import ConditionalStatementNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context

_MAX_CHAIN_LENGTH = 10


@rule_runner.register
class LongElseIfChainRule(Rule):
    """Flags the first branch past `_MAX_CHAIN_LENGTH` of an `if ... else if ... else if ...` chain.

    A chain is one decision with several alternatives, so it is not nesting and `DEEPLY_NESTED_BLOCK` does not
    count it; a long one is a table written as conditions, which a `case` statement states more directly. Fires
    once per chain, on the first branch past the limit, not on every branch after it. A project convention."""

    code = "LONG_ELSE_IF_CHAIN"
    claim = Claim.CONVENTION
    message = f"if/else-if chain has more than {_MAX_CHAIN_LENGTH} branches; consider a case statement"
    category = RuleCategory.RTL_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (ConditionalStatementNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return else_if_chain_position(vnode.raw, cache=ctx) == _MAX_CHAIN_LENGTH + 1
