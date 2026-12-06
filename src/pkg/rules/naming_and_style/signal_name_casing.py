from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import (
    declarator_is_enum_member,
    declarator_is_parameter,
    declarator_is_struct_or_union_member,
    declarator_name,
)
from ...parser.types import DeclaratorNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner
from ._naming_conventions import is_lower_snake_case

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class SignalNameCasingRule(Rule):
    code = "SIGNAL_NAME_CASING"
    claim = Claim.CONVENTION
    message = "Signal name is not lower_snake_case"
    category = RuleCategory.RTL_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (DeclaratorNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if not isinstance(vnode.raw, DeclaratorNode):
            return False
        if declarator_is_parameter(ctx) or declarator_is_enum_member(ctx) or declarator_is_struct_or_union_member(ctx):
            return False
        name = declarator_name(vnode.raw)
        return name is not None and not is_lower_snake_case(name)
