from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_randsequence_statement_node
from ...parser.types import RandSequenceStatementNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoRandsequenceRule(Rule):
    code = "NO_RANDSEQUENCE"
    claim = Claim.CONVENTION
    message = "Use of randsequence blocks is discouraged in synthesizable RTL; randsequence is a verification-oriented control construct"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (RandSequenceStatementNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_randsequence_statement_node(vnode.raw)
