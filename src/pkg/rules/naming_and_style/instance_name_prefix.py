from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import enclosing_primitive_instantiation, hierarchical_instance_name
from ...parser.types import HierarchicalInstanceNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class InstanceNamePrefixRule(Rule):
    code = "INSTANCE_NAME_PREFIX"
    claim = Claim.CONVENTION
    message = "Instance name missing expected prefix (u_/i_)"
    category = RuleCategory.RTL_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (HierarchicalInstanceNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if not isinstance(vnode.raw, HierarchicalInstanceNode):
            return False
        if enclosing_primitive_instantiation(ctx) is not None:
            return False
        name = hierarchical_instance_name(vnode.raw)
        return name is not None and not name.startswith(("u_", "i_"))
