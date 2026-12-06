from typing import TYPE_CHECKING

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ...parser.syntax import is_unlabeled_generate_block
from ...parser.types import GenerateBlockNode
from ...vnodes.base_vnode import BaseVNode
from ..base_rule import Rule
from ..rule_runner import rule_runner

if TYPE_CHECKING:
    from ...walk.context import Context


@rule_runner.register
class MissingGenerateBlockLabelRule(Rule):
    code = "MISSING_GENERATE_BLOCK_LABEL"
    claim = Claim.CONVENTION
    message = "Generate block is missing an explicit label"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.LEGACY_VERILOG,)
    target_node_types = (GenerateBlockNode,)

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_unlabeled_generate_block(vnode.raw)
