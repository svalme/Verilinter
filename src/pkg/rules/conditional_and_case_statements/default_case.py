from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_endcase_token
from ...parser.types import Token
from ...vnodes.base_vnode import BaseVNode
from ...walk.context import Context, ContextFlag
from ..base_rule import Rule
from ..rule_runner import rule_runner

@rule_runner.register
class DefaultCaseRule(Rule):
    code = "DEFAULT_CASE"
    claim = Claim.RISK
    mechanism = "omission"
    message = "Case statement missing default case"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (Token,)

    def applies(self, vnode: BaseVNode, ctx: Context) -> bool:
        return is_endcase_token(vnode.raw) \
            and ctx.has(ContextFlag.CASE_GENERATE) \
            and not ctx.has(ContextFlag.DEFAULT)
