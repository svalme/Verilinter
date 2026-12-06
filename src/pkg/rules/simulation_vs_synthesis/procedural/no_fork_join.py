from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_parallel_block_statement
from ....parser.types import BlockStatementNode
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule
from ...rule_runner import rule_runner

if TYPE_CHECKING:
    from ....walk.context import Context


@rule_runner.register
class NoForkJoinRule(Rule):
    code = "NO_FORK_JOIN"
    claim = Claim.CONVENTION
    message = "Use of fork/join style parallel blocks is discouraged in synthesizable RTL"
    category = RuleCategory.RTL_SUBSET
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (BlockStatementNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_parallel_block_statement(vnode.raw)
