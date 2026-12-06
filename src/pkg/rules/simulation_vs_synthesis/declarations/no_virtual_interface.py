from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_virtual_interface_type_node
from ....parser.types import VirtualInterfaceTypeNode
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule
from ...rule_runner import rule_runner

if TYPE_CHECKING:
    from ....walk.context import Context


@rule_runner.register
class NoVirtualInterfaceRule(Rule):
    code = "NO_VIRTUAL_INTERFACE"
    claim = Claim.CONVENTION
    message = "Use of virtual interface declarations is discouraged in synthesizable RTL; virtual interfaces are a testbench-only construct"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = (VirtualInterfaceTypeNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_virtual_interface_type_node(vnode.raw)
