from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_immediate_assertion_node
from ...parser.types import ImmediateAssertionStatementNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoImmediateAssertionRule(Rule):
    code = "NO_IMMEDIATE_ASSERTION"
    claim = Claim.CONVENTION
    message = "Use of immediate assertions (assert/assume/cover) is discouraged in synthesizable RTL; assertions belong in verification, not design"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (ImmediateAssertionStatementNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_immediate_assertion_node(vnode.raw)
