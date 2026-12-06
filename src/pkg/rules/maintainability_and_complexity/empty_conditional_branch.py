from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_empty_conditional_or_case_branch
from ...parser.types import BlockStatementNode, EmptyStatementNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class EmptyConditionalBranchRule(Rule):
    """Flags an `if`, `else` or case-item branch that holds no statement: an empty `begin ... end` block or a null
    statement (a lone `;`). The language allows both, so this is a risk and not an error: the branch is an
    omission, and nothing in the code shows that a statement was not forgotten."""

    code = "EMPTY_CONDITIONAL_BRANCH"
    claim = Claim.RISK
    mechanism = "omission"
    message = "if/else branch or case item body is empty"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (BlockStatementNode, EmptyStatementNode)

    def applies(self, vnode: BaseVNode, _ctx: "Context") -> bool:
        return is_empty_conditional_or_case_branch(vnode.raw)
