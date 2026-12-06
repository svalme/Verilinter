from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...analysis.expressions.select_widths import is_illegal_indexed_part_select_width
from ...parser.types import RangeSelectNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class IndexedPartSelectWidthRule(Rule):
    code = "INDEXED_PART_SELECT_WIDTH"
    claim = Claim.DEFECT
    message = "Width of indexed part-select (+: / -:) must be a constant positive integer expression"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (RangeSelectNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        try:
            scope = ctx.scope()
        except Exception:
            scope = None
        return is_illegal_indexed_part_select_width(vnode.raw, scope=scope)
