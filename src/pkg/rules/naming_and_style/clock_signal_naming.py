from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...classifiers.clock import classify_clock
from ...parser.types import ProceduralBlockNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..name_lookup import named_symbol
from ..rule_runner import rule_runner
from ._naming_conventions import without_port_direction_suffix

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class ClockSignalNamingRule(Rule):
    code = "CLOCK_SIGNAL_NAMING"
    claim = Claim.CONVENTION
    message = "Clock signal is not named 'clk' or suffixed '_clk'"
    category = RuleCategory.RTL_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (ProceduralBlockNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        clock = classify_clock(vnode.raw)
        if not clock.is_stated or clock.value is None:
            return False
        name = clock.value
        # A clock that is a port carries the direction suffix the port naming rule requires (`clk_i`), so the
        # suffix is not part of the clock name; a clock that is not a port has no such suffix to take off. A
        # qualified clock (`bus.clk`, `pkg::clk`) is a member of something else, not a name in this scope.
        if clock.evidence == {name}:
            symbol = named_symbol(ctx.scope(), name)
            if symbol is not None and symbol.is_port:
                name = without_port_direction_suffix(name, symbol.port_direction)
        return name != "clk" and not name.endswith("_clk")
