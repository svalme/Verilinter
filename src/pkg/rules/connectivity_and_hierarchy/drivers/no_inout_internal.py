from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_inout_port_declaration_in_body, port_declaration_names_a_port
from ....parser.types import PortDeclarationNode
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule
from ...rule_runner import rule_runner

if TYPE_CHECKING:
    from ....walk.context import Context


@rule_runner.register
class NoInternalInoutRule(Rule):
    """Flags an `inout` declaration in a module body that names something that is not a port of the module: the
    module declares its ports in the header, has no port list, or the name is not in the port list. The language
    rejects it. An `inout` declared in the body for a name that is in the non-ANSI port list is legal and is
    `NO_NON_ANSI_INOUT_PORT`."""

    code = "NO_INOUT_INTERNAL"
    claim = Claim.DEFECT
    message = "Internal inout declarations are not allowed"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (PortDeclarationNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_inout_port_declaration_in_body(vnode.raw) and not port_declaration_names_a_port(vnode.raw)
