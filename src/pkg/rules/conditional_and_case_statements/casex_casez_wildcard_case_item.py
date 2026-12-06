from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...analysis.structures.case_patterns import has_casex_casez_wildcard_case_item
from ...parser.types import CaseStatementNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class CasexCasezWildcardCaseItemRule(Rule):
    code = "CASEX_CASEZ_WILDCARD_CASE_ITEM"
    claim = Claim.RISK
    message = "casex/casez case item is composed entirely of wildcard bits and silently matches every value"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.LEGACY_VERILOG,)
    target_node_types = (CaseStatementNode,)

    def applies(self, vnode: BaseVNode, _ctx: "Context") -> bool:
        return has_casex_casez_wildcard_case_item(vnode.raw)
