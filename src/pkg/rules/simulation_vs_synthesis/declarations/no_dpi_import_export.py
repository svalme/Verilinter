from typing import TYPE_CHECKING

from ....vocabulary.findings.claim import Claim
from ....vocabulary.findings.profile import RuleProfile
from ....vocabulary.findings.category import RuleCategory
from ....parser.syntax import is_dpi_import_export_node
from ....parser.types import DPI_IMPORT_EXPORT_NODE_TYPES
from ....vnodes.base_vnode import BaseVNode
from ...base_rule import Rule
from ...rule_runner import rule_runner

if TYPE_CHECKING:
    from ....walk.context import Context


@rule_runner.register
class NoDpiImportExportRule(Rule):
    code = "NO_DPI_IMPORT_EXPORT"
    claim = Claim.CONVENTION
    message = "Use of DPI import/export declarations is discouraged in synthesizable RTL; DPI is a simulation/foreign-code bridge"
    category = RuleCategory.SV_SUBSET
    default_profiles = (RuleProfile.SV_RTL_SUBSET,)
    target_node_types = DPI_IMPORT_EXPORT_NODE_TYPES

    def applies(self, vnode: BaseVNode, ctx: "Context") -> bool:
        return is_dpi_import_export_node(vnode.raw)
