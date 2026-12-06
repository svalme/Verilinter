from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import declarator_is_parameter, declarator_name
from ...parser.types import DeclaratorNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner
from ._naming_conventions import is_upper_snake_case

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class ParameterNameCasingRule(Rule):
    code = "PARAMETER_NAME_CASING"
    claim = Claim.CONVENTION
    message = "Parameter name is not ALL_CAPS_WITH_UNDERSCORES"
    category = RuleCategory.RTL_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (DeclaratorNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if not isinstance(vnode.raw, DeclaratorNode):
            return False
        if not declarator_is_parameter(ctx):
            return False
        name = declarator_name(vnode.raw)
        return name is not None and not is_upper_snake_case(name)
