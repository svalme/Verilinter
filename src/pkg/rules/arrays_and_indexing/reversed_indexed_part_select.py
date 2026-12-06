from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_reversed_indexed_part_select
from ...parser.types import RangeSelectNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class ReversedIndexedPartSelectRule(Rule):
    code = "REVERSED_INDEXED_PART_SELECT"
    claim = Claim.RISK
    message = "Reversed indexed part-select operator ':+` or `:-` used instead of `+:` or `-:`"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (RangeSelectNode,)

    def applies(self, vnode: BaseVNode, _ctx: "Context") -> bool:
        return is_reversed_indexed_part_select(vnode.raw)
