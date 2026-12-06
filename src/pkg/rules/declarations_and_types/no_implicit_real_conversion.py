from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...analysis.assignments.real_number_conversions import assignment_is_implicit_real_conversion, declarator_is_implicit_real_conversion
from ...parser.types import BinaryExpressionNode, DeclaratorNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoImplicitRealConversionRule(Rule):
    code = "NO_IMPLICIT_REAL_CONVERSION"
    claim = Claim.RISK
    message = "Implicit conversion of real or fractional value to integral target loses fractional precision"
    category = RuleCategory.DECLARATIONS_AND_TYPES
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (DeclaratorNode, BinaryExpressionNode)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        raw = vnode.raw
        if declarator_is_implicit_real_conversion(raw):
            return True
        if assignment_is_implicit_real_conversion(raw):
            return True
        return False
