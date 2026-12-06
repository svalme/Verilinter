from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import unique_priority_if_without_else
from ...parser.types import ConditionalStatementNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class UniquePriorityIfWithoutElseRule(Rule):
    """Flags an `if` chain marked `unique` or `priority` that has no final `else`. The standard says a violation
    report is issued when no condition matches unless there is an explicit `else`, so the chain can report a
    violation at run time, and an `else` settles it. A risk with the omission mechanism: nothing in the code shows the
    conditions cover every case. `unique0 if` reports no violation when none matches and is not covered. The keyword
    itself is `NO_UNIQUE_IF` and `NO_PRIORITY_IF`; reported once per chain, at its first `if`."""

    code = "UNIQUE_PRIORITY_IF_WITHOUT_ELSE"
    claim = Claim.RISK
    mechanism = "omission"
    message = "unique/priority if chain has no final else: a violation is reported when no condition matches"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (ConditionalStatementNode,)

    def applies(self, vnode: BaseVNode, _ctx: "Context") -> bool:
        return unique_priority_if_without_else(vnode.raw)
