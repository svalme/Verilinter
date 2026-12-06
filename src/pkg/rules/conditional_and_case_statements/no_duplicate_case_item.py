from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...constructs.case_statement import case_statement_view
from ...parser.syntax import source_text_for_node
from ...parser.types import CaseStatementNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner


def _has_duplicate_case_item(vnode: BaseVNode) -> bool:
    case = case_statement_view(vnode.raw)
    if case is None:
        return False
    seen: set[str] = set()

    for item in case.items:
        for expression in case.expressions_of(item):
            key = source_text_for_node(expression, vnode.tree)
            if key is None:
                continue
            if key in seen:
                return True
            seen.add(key)

    return False


@rule_runner.register
class NoDuplicateCaseItemRule(Rule):
    code = "NO_DUPLICATE_CASE_ITEM"
    claim = Claim.RISK
    message = "Duplicate case item detected"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (CaseStatementNode,)

    def applies(self, vnode: BaseVNode, _ctx: object) -> bool:
        return _has_duplicate_case_item(vnode)
