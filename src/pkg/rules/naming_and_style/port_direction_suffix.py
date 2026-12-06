from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import declarator_is_port, declarator_name, declarator_port_direction
from ...parser.types import DeclaratorNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner
from ...vocabulary.symbols.scope_kind import SUBROUTINE_SCOPE_KINDS
from ._naming_conventions import PORT_DIRECTION_SUFFIX_BY_DIRECTION

if TYPE_CHECKING:
    from ...walk.context import Context

@rule_runner.register
class PortDirectionSuffixRule(Rule):
    code = "PORT_DIRECTION_SUFFIX"
    claim = Claim.CONVENTION
    message = "Port name missing expected direction suffix (_i/_o/_io)"
    category = RuleCategory.RTL_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (DeclaratorNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        if ctx.scope().kind in SUBROUTINE_SCOPE_KINDS:
            return False
        if not isinstance(vnode.raw, DeclaratorNode):
            return False
        if not declarator_is_port(ctx):
            return False
        direction = declarator_port_direction(ctx)
        suffix = PORT_DIRECTION_SUFFIX_BY_DIRECTION.get(direction)
        if suffix is None:
            return False
        name = declarator_name(vnode.raw)
        return name is not None and not name.endswith(suffix)
