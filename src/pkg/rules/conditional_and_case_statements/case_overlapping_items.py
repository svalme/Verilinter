from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...constructs.case_statement import case_statement_view
from ...parser.types import CaseStatementNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner


@rule_runner.register
class CaseOverlappingItemsRule(Rule):
    code = "CASE_OVERLAPPING_ITEMS"
    claim = Claim.RISK
    message = "Case statement contains duplicate or overlapping case items"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (CaseStatementNode,)
    overlaps_with = ("NO_DUPLICATE_CASE_ITEM",)

    def applies(self, vnode: BaseVNode, _ctx: object) -> bool:
        case = case_statement_view(vnode.raw)
        return case is not None and case.has_overlapping_items
