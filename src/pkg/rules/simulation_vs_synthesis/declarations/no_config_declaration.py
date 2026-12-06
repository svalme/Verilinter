from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_config_declaration_node
from ....parser.types import ConfigDeclarationNode
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule
from ...rule_runner import rule_runner

if TYPE_CHECKING:
    from ....walk.context import Context


@rule_runner.register
class NoConfigDeclarationRule(Rule):
    code = "NO_CONFIG_DECLARATION"
    claim = Claim.CONVENTION
    message = "Use of config declarations is discouraged in synthesizable RTL; library/config binding is a compilation-flow concern, not design intent"
    category = RuleCategory.CLASSIC_RTL_EXCLUSION
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET)
    target_node_types = (ConfigDeclarationNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_config_declaration_node(vnode.raw)
