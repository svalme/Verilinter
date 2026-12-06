from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.confidence import Confidence
from ...parser.syntax import is_explicit_xz_value_literal
from ...parser.types import LITERAL_EXPRESSION_NODE_TYPES
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class ExplicitXZLiteralRule(Rule):
    code = "EXPLICIT_XZ_LITERAL"
    claim = Claim.RISK
    message = "Explicit X/Z literal used as a value; unsynthesizable and defeats reset/comparison determinism"
    category = RuleCategory.RTL_CORRECTNESS
    confidence = Confidence.DEFINITE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = LITERAL_EXPRESSION_NODE_TYPES

    def applies(self, vnode: BaseVNode, _ctx: "Context") -> bool:
        return is_explicit_xz_value_literal(vnode.raw)
