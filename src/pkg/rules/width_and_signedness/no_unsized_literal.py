from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...vocabulary.findings.confidence import Confidence
from ...parser.syntax import is_unsized_literal_in_flagged_value_context
from ...parser.types import LITERAL_EXPRESSION_NODE_TYPES
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoUnsizedLiteralRule(Rule):
    code = "NO_UNSIZED_LITERAL"
    claim = Claim.CONVENTION
    message = "Unsized decimal literal used as an assigned value; its width will be inferred and may mismatch the target"
    category = RuleCategory.RTL_STYLE
    confidence = Confidence.DEFINITE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = LITERAL_EXPRESSION_NODE_TYPES

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_unsized_literal_in_flagged_value_context(vnode.raw)
