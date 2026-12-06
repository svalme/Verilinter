from typing import TYPE_CHECKING, Any

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_empty_non_ansi_port, port_connection_style
from ....parser.types import EmptyNonAnsiPortNode, EmptyPortConnectionNode
from ....vocabulary.symbols.binding_style import BindingStyle
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule
from ...rule_runner import rule_runner

if TYPE_CHECKING:
    from ....walk.context import Context


@rule_runner.register
class NullPortRule(Rule):
    code = "NULLPORT"
    claim = Claim.RISK
    message = "Null port on module (perhaps extraneous comma)"
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (EmptyNonAnsiPortNode, EmptyPortConnectionNode)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_empty_non_ansi_port(vnode.raw) or port_connection_style(vnode.raw) is BindingStyle.EMPTY

    def report(self, vnode: BaseVNode) -> dict[str, Any]:
        loc = vnode.location or {}
        if port_connection_style(vnode.raw) is BindingStyle.EMPTY:
            msg = "Empty (null) port connection in module instance (perhaps extraneous comma)"
        else:
            msg = "Null port on module (perhaps extraneous comma)"
        diagnostic = self.report_at(loc, msg)
        return diagnostic
