from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_force_release_token
from ....parser.types import Token
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule
from ...rule_runner import rule_runner

if TYPE_CHECKING:
    from ....walk.context import Context


@rule_runner.register
class NoForceReleaseRule(Rule):
    code = "NO_FORCE_RELEASE"
    claim = Claim.CONVENTION
    message = "Use of force/release is discouraged in RTL; prefer explicit structural or procedural intent"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (Token,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_force_release_token(vnode.raw)
