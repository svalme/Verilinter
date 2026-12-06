from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_missing_timescale_directive
from ...parser.types import ModuleDeclarationNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class MissingTimescaleDirectiveRule(Rule):
    """Flags a file with no `timescale directive before its first module declaration. The language accepts the
    file, but without a timescale the unit of every delay is the simulator's default, and a file set that mixes
    files with and without one is rejected. A risk with the omission mechanism: nothing in the file shows the
    directive was not forgotten."""

    code = "MISSING_TIMESCALE_DIRECTIVE"
    claim = Claim.RISK
    mechanism = "omission"
    message = "File has no `timescale directive before its first module declaration"
    category = RuleCategory.RTL_SUBSET
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (ModuleDeclarationNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_missing_timescale_directive(vnode.raw, vnode.tree)
