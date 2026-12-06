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
class NoNonAnsiInoutPortRule(Rule):
    """Flags an `inout` port that is declared in the module body (`module m(bus); inout bus;`) and not in the port
    list. The language allows this older, non-ANSI style, so the finding is a project convention and makes no claim
    about behavior. A body declaration of a name that is not a port is `NO_INOUT_INTERNAL`."""

    code = "NO_NON_ANSI_INOUT_PORT"
    claim = Claim.CONVENTION
    message = "inout port is declared in the module body; declare it in the port list"
    category = RuleCategory.RTL_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (PortDeclarationNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_inout_port_declaration_in_body(vnode.raw) and port_declaration_names_a_port(vnode.raw)
