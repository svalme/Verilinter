from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_extra_module_declaration_in_file
from ...parser.types import ModuleDeclarationNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class OneModulePerFileRule(Rule):
    code = "ONE_MODULE_PER_FILE"
    claim = Claim.CONVENTION
    message = "File declares more than one module; keep one module per file"
    category = RuleCategory.MODULE_STYLE
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)
    target_node_types = (ModuleDeclarationNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_extra_module_declaration_in_file(vnode.raw, vnode.tree)
