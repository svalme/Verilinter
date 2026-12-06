from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_dynamic_array_dimension_node
from ...parser.types import VariableDimensionNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class NoDynamicArrayRule(Rule):
    code = "NO_DYNAMIC_ARRAY"
    claim = Claim.CONVENTION
    message = "Use of dynamic array declarations (arr[]) is discouraged in synthesizable RTL; dynamic arrays are a software-oriented SystemVerilog construct"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (VariableDimensionNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_dynamic_array_dimension_node(vnode.raw)
