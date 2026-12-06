from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import enclosing_case_statement, has_default_case_item, is_endcase_token
from ...parser.types import Token
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoDefaultCaseStatementRule(Rule):
    code = "NO_DEFAULT_CASE_STATEMENT"
    claim = Claim.RISK
    mechanism = "omission"
    message = "Case statement missing default case"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (Token,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if not is_endcase_token(vnode.raw):
            return False

        case_statement = enclosing_case_statement(ctx)
        if case_statement is None:
            return False

        return not has_default_case_item(case_statement.raw)
